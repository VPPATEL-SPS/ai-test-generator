"""Sandboxed test execution using Docker containers."""

import tempfile
import time
from pathlib import Path
from typing import Any, Optional

import docker
from docker.models.containers import Container
from loguru import logger


class TestRunnerError(Exception):
    """Custom exception for TestRunner errors."""

    pass


class TestRunner:
    """Executes tests in isolated Docker containers for safe sandboxed execution."""

    # Docker image configurations for each language
    LANGUAGE_CONFIGS = {
        "python": {
            "image": "python:3.11-slim",
            "test_command": "pytest",
            "install_command": "pip install pytest",
            "test_args": ["-v", "--tb=short", "--no-header"],
        },
        "javascript": {
            "image": "node:18-alpine",
            "test_command": "npm",
            "install_command": "npm install --save-dev jest",
            "test_args": ["test"],
        },
    }

    CONTAINER_TIMEOUT = 60  # seconds
    TEMP_TEST_PATH = "/tmp/test_file"

    def __init__(self, image_overrides: Optional[dict[str, str]] = None) -> None:
        """Initialize the TestRunner.

        Args:
            image_overrides: Optional dictionary to override default Docker images.
                           Example: {"python": "python:3.12-slim"}

        Raises:
            TestRunnerError: If Docker client cannot be initialized.
        """
        try:
            self.client = docker.from_env()
            # Test connection by getting Docker version
            self.client.version()
            logger.info("Docker client initialized successfully")
        except Exception as e:
            raise TestRunnerError(
                f"Failed to initialize Docker client. Ensure Docker daemon is running: {e}"
            ) from e

        # Apply image overrides if provided
        self.language_configs = self.LANGUAGE_CONFIGS.copy()
        if image_overrides:
            for lang, image in image_overrides.items():
                if lang in self.language_configs:
                    self.language_configs[lang]["image"] = image
                    logger.info(f"Using custom image for {lang}: {image}")

        self.containers_created: list[str] = []

    def run_test(
        self,
        test_code: str,
        original_file_path: Optional[str] = None,
        language: str = "python",
        timeout: int = CONTAINER_TIMEOUT,
        repo_path: Optional[Path] = None,
    ) -> dict[str, Any]:
        """Execute test code in an isolated Docker container.

        Args:
            test_code: The test code to execute.
            original_file_path: Path to the original source file being tested (for context).
            language: Programming language ('python' or 'javascript').
            timeout: Container execution timeout in seconds.
            repo_path: Optional path to the repository for dependency detection and installation.

        Returns:
            Dictionary containing:
                - success (bool): Whether tests passed
                - exit_code (int): Container exit code
                - logs (str): Combined stdout and stderr from test execution
                - duration (float): Execution time in seconds
                - container_id (str): Docker container ID for reference

        Raises:
            TestRunnerError: If language is unsupported, test code is invalid, or execution fails.

        Example:
            >>> runner = TestRunner()
            >>> result = runner.run_test(
            ...     test_code="import pytest\\ndef test_add():\\n    assert 1 + 1 == 2",
            ...     language="python"
            ... )
            >>> if result["success"]:
            ...     print("All tests passed!")
            >>> else:
            ...     print(f"Tests failed: {result['logs']}")
        """
        # Validate inputs
        if language not in self.LANGUAGE_CONFIGS:
            raise TestRunnerError(
                f"Unsupported language: {language}. "
                f"Supported: {', '.join(self.LANGUAGE_CONFIGS.keys())}"
            )

        if not test_code or not test_code.strip():
            raise TestRunnerError("test_code cannot be empty")

        config = self.language_configs[language]
        start_time = time.time()
        container: Optional[Container] = None

        try:
            logger.info(f"Running {language} tests with image {config['image']}")

            # Pull the image if not present
            try:
                self.client.images.pull(config["image"])
                logger.debug(f"Pulled image {config['image']}")
            except Exception as e:
                logger.warning(f"Could not pull image {config['image']}: {e}")

            # Prepare the test command
            test_file_ext = ".py" if language == "python" else ".js"
            test_file_name = f"test_file{test_file_ext}"
            test_file_path = f"{self.TEMP_TEST_PATH}/{test_file_name}"

            # Build the command to run inside the container
            if language == "python":
                command = self._build_python_command(test_file_path, config)
            else:  # javascript
                command = self._build_javascript_command(test_file_path, config)

            logger.debug(f"Container command: {command}")

            # Create and run the container
            container = self.client.containers.run(
                config["image"],
                command,
                stdin_open=False,
                stdout=True,
                stderr=True,
                remove=False,  # Don't auto-remove to inspect
                timeout=timeout,
                environment=self._get_environment_vars(language),
            )

            logger.info(f"Container created: {container.id[:12]}")
            self.containers_created.append(container.id)

            # Detect and install dependencies if repo_path is provided
            if repo_path:
                try:
                    self.detect_and_install_dependencies(repo_path, container, language)
                except TestRunnerError as e:
                    logger.warning(f"Dependency installation failed: {e}. Continuing with test execution.")

            # Write test code to the container
            self._write_test_to_container(container, test_code, test_file_path, language)

            # Execute the test command
            exit_code, logs = self._execute_in_container(container, command, timeout)

            duration = time.time() - start_time
            success = exit_code == 0

            logger.info(
                f"Test execution completed: success={success}, "
                f"exit_code={exit_code}, duration={duration:.2f}s"
            )

            return {
                "success": success,
                "exit_code": exit_code,
                "logs": logs,
                "duration": duration,
                "container_id": container.id,
                "language": language,
            }

        except docker.errors.ContainerError as e:
            logger.error(f"Container execution failed: {e}")
            raise TestRunnerError(f"Test execution failed: {e}") from e
        except Exception as e:
            logger.error(f"Unexpected error during test execution: {e}")
            raise TestRunnerError(f"Unexpected error: {e}") from e
        finally:
            # Cleanup container
            if container:
                try:
                    self._cleanup_container(container)
                except Exception as cleanup_error:
                    logger.warning(f"Error during container cleanup: {cleanup_error}")

    def run_tests_batch(
        self,
        test_cases: list[dict[str, Any]],
        language: str = "python",
        repo_path: Optional[Path] = None,
    ) -> list[dict[str, Any]]:
        """Execute multiple test cases sequentially.

        Args:
            test_cases: List of test case dictionaries with keys:
                       - test_code (required): Test code to execute
                       - original_file_path (optional): Path to original file
                       - timeout (optional): Test-specific timeout
            language: Programming language.
            repo_path: Optional path to the repository for dependency detection and installation.

        Returns:
            List of result dictionaries (one per test case).

        Example:
            >>> test_cases = [
            ...     {"test_code": "def test_1(): assert True"},
            ...     {"test_code": "def test_2(): assert 1 == 1"},
            ... ]
            >>> results = runner.run_tests_batch(test_cases, "python")
        """
        results = []
        for i, test_case in enumerate(test_cases):
            try:
                logger.info(f"Executing test case {i + 1}/{len(test_cases)}")
                result = self.run_test(
                    test_code=test_case.get("test_code", ""),
                    original_file_path=test_case.get("original_file_path"),
                    language=language,
                    timeout=test_case.get("timeout", self.CONTAINER_TIMEOUT),
                    repo_path=repo_path,
                )
                results.append(result)
            except TestRunnerError as e:
                logger.error(f"Test case {i} failed: {e}")
                results.append(
                    {
                        "success": False,
                        "exit_code": -1,
                        "logs": str(e),
                        "duration": 0.0,
                        "container_id": None,
                        "language": language,
                        "error": str(e),
                    }
                )

        return results

    def cleanup_all_containers(self) -> None:
        """Stop and remove all containers created by this runner.

        Should be called when done to ensure cleanup of resources.
        """
        logger.info(f"Cleaning up {len(self.containers_created)} container(s)")
        for container_id in self.containers_created:
            try:
                container = self.client.containers.get(container_id)
                self._cleanup_container(container)
            except Exception as e:
                logger.warning(f"Could not cleanup container {container_id[:12]}: {e}")

    def detect_and_install_dependencies(
        self,
        repo_path: Path,
        container: Container,
        language: str = "python",
    ) -> bool:
        """Detect and install dependencies for the target repository in a Docker container.

        Detects dependency files based on language and installs them inside the container:
        - Python: Looks for requirements.txt or pyproject.toml
        - JavaScript: Looks for package.json

        Args:
            repo_path: Path to the repository root directory.
            container: Docker container instance to install dependencies in.
            language: Programming language ('python' or 'javascript').

        Returns:
            True if dependencies were found and installed successfully, False if no dependencies found.

        Raises:
            TestRunnerError: If dependency installation fails.

        Example:
            >>> runner = TestRunner()
            >>> container = runner.client.containers.run(config["image"], "sleep 300", remove=False)
            >>> success = runner.detect_and_install_dependencies(Path("/path/to/repo"), container, "python")
            >>> container.stop()
        """
        repo_path = Path(repo_path)

        if language == "python":
            return self._install_python_dependencies(repo_path, container)
        elif language == "javascript":
            return self._install_javascript_dependencies(repo_path, container)
        else:
            logger.warning(f"Dependency detection not supported for language: {language}")
            return False

    def _install_python_dependencies(self, repo_path: Path, container: Container) -> bool:
        """Detect and install Python dependencies.

        Looks for requirements.txt or pyproject.toml and installs them.

        Args:
            repo_path: Repository path.
            container: Docker container instance.

        Returns:
            True if dependencies were installed, False if none found.

        Raises:
            TestRunnerError: If installation fails.
        """
        requirements_file = repo_path / "requirements.txt"
        pyproject_file = repo_path / "pyproject.toml"

        if requirements_file.exists():
            logger.info(f"Found requirements.txt: {requirements_file}")
            return self._pip_install_requirements(container, "/tmp/requirements.txt")
        elif pyproject_file.exists():
            logger.info(f"Found pyproject.toml: {pyproject_file}")
            return self._pip_install_pyproject(container, "/tmp/pyproject.toml")
        else:
            logger.debug("No Python dependency files found (requirements.txt or pyproject.toml)")
            return False

    def _install_javascript_dependencies(self, repo_path: Path, container: Container) -> bool:
        """Detect and install JavaScript dependencies.

        Looks for package.json and runs npm install.

        Args:
            repo_path: Repository path.
            container: Docker container instance.

        Returns:
            True if npm install was executed, False if package.json not found.

        Raises:
            TestRunnerError: If npm install fails.
        """
        package_json = repo_path / "package.json"

        if package_json.exists():
            logger.info(f"Found package.json: {package_json}")
            return self._npm_install(container)
        else:
            logger.debug("No package.json found")
            return False

    def _pip_install_requirements(self, container: Container, requirements_path: str) -> bool:
        """Install Python dependencies from requirements.txt.

        Args:
            container: Docker container instance.
            requirements_path: Path to requirements.txt inside the container.

        Returns:
            True if installation succeeded.

        Raises:
            TestRunnerError: If pip install fails.
        """
        try:
            logger.info("Installing Python dependencies from requirements.txt")
            cmd = f"pip install -r {requirements_path} --quiet"
            result = container.exec_run(cmd, timeout=300)

            if result.exit_code != 0:
                output = result.output.decode("utf-8", errors="replace") if result.output else ""
                logger.warning(f"pip install returned exit code {result.exit_code}: {output}")
                raise TestRunnerError(
                    f"Failed to install Python dependencies: {output}"
                )

            logger.info("Python dependencies installed successfully")
            return True

        except docker.errors.APIError as e:
            raise TestRunnerError(f"Failed to execute pip install in container: {e}") from e

    def _pip_install_pyproject(self, container: Container, pyproject_path: str) -> bool:
        """Install Python dependencies from pyproject.toml.

        Args:
            container: Docker container instance.
            pyproject_path: Path to pyproject.toml inside the container.

        Returns:
            True if installation succeeded.

        Raises:
            TestRunnerError: If pip install fails.
        """
        try:
            logger.info("Installing Python dependencies from pyproject.toml")
            # First install pip and build tools
            setup_cmd = "pip install --upgrade pip setuptools wheel --quiet"
            result = container.exec_run(setup_cmd, timeout=60)

            if result.exit_code != 0:
                logger.warning(f"Failed to upgrade pip/setuptools: {result.output}")

            # Install from pyproject.toml using pip
            cmd = f"pip install -e {Path(pyproject_path).parent} --quiet"
            result = container.exec_run(cmd, timeout=300)

            if result.exit_code != 0:
                output = result.output.decode("utf-8", errors="replace") if result.output else ""
                logger.warning(f"pip install returned exit code {result.exit_code}: {output}")
                raise TestRunnerError(
                    f"Failed to install Python dependencies: {output}"
                )

            logger.info("Python dependencies from pyproject.toml installed successfully")
            return True

        except docker.errors.APIError as e:
            raise TestRunnerError(f"Failed to execute pip install in container: {e}") from e

    def _npm_install(self, container: Container) -> bool:
        """Install JavaScript dependencies using npm.

        Args:
            container: Docker container instance.

        Returns:
            True if npm install succeeded.

        Raises:
            TestRunnerError: If npm install fails.
        """
        try:
            logger.info("Running npm install")
            cmd = "cd /tmp && npm install --quiet"
            result = container.exec_run(cmd, timeout=300)

            if result.exit_code != 0:
                output = result.output.decode("utf-8", errors="replace") if result.output else ""
                logger.warning(f"npm install returned exit code {result.exit_code}: {output}")
                raise TestRunnerError(
                    f"Failed to install JavaScript dependencies: {output}"
                )

            logger.info("JavaScript dependencies installed successfully")
            return True

        except docker.errors.APIError as e:
            raise TestRunnerError(f"Failed to execute npm install in container: {e}") from e

    # Private helper methods

    @staticmethod
    def _build_python_command(test_file_path: str, config: dict[str, Any]) -> str:
        """Build the Python test execution command.

        Args:
            test_file_path: Path to the test file inside the container.
            config: Language configuration dictionary.

        Returns:
            Complete shell command to execute.
        """
        test_cmd = config["test_command"]
        test_args = " ".join(config["test_args"])
        return f"bash -c 'pip install pytest > /dev/null 2>&1 && {test_cmd} {test_file_path} {test_args}'"

    @staticmethod
    def _build_javascript_command(test_file_path: str, config: dict[str, Any]) -> str:
        """Build the JavaScript test execution command.

        Args:
            test_file_path: Path to the test file inside the container.
            config: Language configuration dictionary.

        Returns:
            Complete shell command to execute.
        """
        # For JavaScript, we need to set up a package.json and run jest
        test_cmd = config["test_command"]
        test_args = " ".join(config["test_args"])
        return (
            f"bash -c 'cd {Path(test_file_path).parent} && "
            f"npm init -y > /dev/null 2>&1 && "
            f"npm install --save-dev jest > /dev/null 2>&1 && "
            f"{test_cmd} {test_args} {Path(test_file_path).name}'"
        )

    @staticmethod
    def _get_environment_vars(language: str) -> dict[str, str]:
        """Get environment variables for the container.

        Args:
            language: Programming language.

        Returns:
            Dictionary of environment variables.
        """
        env_vars = {
            "PYTHONUNBUFFERED": "1",
            "CI": "true",
        }

        if language == "javascript":
            env_vars["npm_config_audit"] = "false"

        return env_vars

    def _write_test_to_container(
        self,
        container: Container,
        test_code: str,
        test_file_path: str,
        language: str,
    ) -> None:
        """Write test code to a file inside the container.

        Args:
            container: Docker container instance.
            test_code: The test code to write.
            test_file_path: Path inside the container where the file should be written.
            language: Programming language.

        Raises:
            TestRunnerError: If writing to container fails.
        """
        try:
            # Create the directory if needed
            dir_path = Path(test_file_path).parent
            container.exec_run(f"mkdir -p {dir_path}")

            # Write the file using echo (simple approach)
            # For larger files, we'd use tarfile
            escaped_code = test_code.replace('"', '\\"').replace("$", "\\$")
            cmd = f'bash -c "cat > {test_file_path} << \'EOF\'\n{test_code}\nEOF"'

            result = container.exec_run(cmd)
            if result.exit_code != 0:
                raise TestRunnerError(
                    f"Failed to write test file: {result.output.decode() if result.output else 'Unknown error'}"
                )

            logger.debug(f"Test code written to {test_file_path} in container")

        except Exception as e:
            logger.error(f"Failed to write test to container: {e}")
            raise TestRunnerError(f"Failed to write test file to container: {e}") from e

    def _execute_in_container(
        self,
        container: Container,
        command: str,
        timeout: int,
    ) -> tuple[int, str]:
        """Execute a command inside the container and capture output.

        Args:
            container: Docker container instance.
            command: Command to execute.
            timeout: Execution timeout in seconds.

        Returns:
            Tuple of (exit_code, logs_output).
        """
        try:
            result = container.exec_run(command, timeout=timeout, privileged=False)
            exit_code = result.exit_code

            # Decode output
            stdout = result.output.decode("utf-8", errors="replace") if result.output else ""
            logs = stdout

            logger.debug(f"Container exit code: {exit_code}")
            logger.debug(f"Container output length: {len(logs)} characters")

            return exit_code, logs

        except docker.errors.APIError as e:
            if "timeout" in str(e).lower():
                logger.error(f"Container execution timed out after {timeout}s")
                raise TestRunnerError(f"Test execution timed out after {timeout}s") from e
            raise TestRunnerError(f"Container execution error: {e}") from e
        except Exception as e:
            logger.error(f"Error executing command in container: {e}")
            raise TestRunnerError(f"Error executing tests: {e}") from e

    def _cleanup_container(self, container: Container) -> None:
        """Stop and remove a container.

        Args:
            container: Docker container instance.
        """
        try:
            # Stop the container if running
            if container.status == "running":
                container.stop(timeout=5)
                logger.debug(f"Stopped container {container.id[:12]}")

            # Remove the container
            container.remove(force=True)
            logger.debug(f"Removed container {container.id[:12]}")

        except Exception as e:
            logger.warning(f"Error cleaning up container: {e}")
            raise TestRunnerError(f"Failed to cleanup container: {e}") from e


class TestExecutionContext:
    """Context manager for managing TestRunner lifecycle."""

    def __init__(self, image_overrides: Optional[dict[str, str]] = None) -> None:
        """Initialize the context manager.

        Args:
            image_overrides: Optional dictionary to override Docker images.
        """
        self.runner = TestRunner(image_overrides=image_overrides)

    def __enter__(self) -> TestRunner:
        """Enter the context."""
        return self.runner

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Exit the context and cleanup."""
        self.runner.cleanup_all_containers()
        logger.info("TestRunner cleanup completed")
