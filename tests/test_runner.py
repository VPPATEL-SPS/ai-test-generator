"""Unit tests for the TestRunner class."""

import pytest
from unittest.mock import MagicMock, patch, Mock

from src.autoqa.sandbox.runner import TestRunner, TestRunnerError, TestExecutionContext


class TestTestRunnerInitialization:
    """Tests for TestRunner initialization."""

    @patch("src.autoqa.sandbox.runner.docker.from_env")
    def test_runner_initialization_success(self, mock_docker_from_env):
        """Test successful TestRunner initialization."""
        mock_client = MagicMock()
        mock_client.version.return_value = {"Version": "20.10.0"}
        mock_docker_from_env.return_value = mock_client

        runner = TestRunner()

        assert runner.client is not None
        assert runner.language_configs is not None
        assert "python" in runner.language_configs
        assert "javascript" in runner.language_configs
        mock_docker_from_env.assert_called_once()

    @patch("src.autoqa.sandbox.runner.docker.from_env")
    def test_runner_initialization_docker_error(self, mock_docker_from_env):
        """Test TestRunner initialization when Docker is not available."""
        mock_docker_from_env.side_effect = Exception("Cannot connect to Docker daemon")

        with pytest.raises(TestRunnerError) as exc_info:
            TestRunner()

        assert "Failed to initialize Docker client" in str(exc_info.value)
        assert "Docker daemon" in str(exc_info.value)

    @patch("src.autoqa.sandbox.runner.docker.from_env")
    def test_runner_initialization_with_image_overrides(self, mock_docker_from_env):
        """Test TestRunner initialization with custom Docker images."""
        mock_client = MagicMock()
        mock_client.version.return_value = {"Version": "20.10.0"}
        mock_docker_from_env.return_value = mock_client

        custom_images = {
            "python": "python:3.12-slim",
            "javascript": "node:20-alpine",
        }

        runner = TestRunner(image_overrides=custom_images)

        assert runner.language_configs["python"]["image"] == "python:3.12-slim"
        assert runner.language_configs["javascript"]["image"] == "node:20-alpine"


class TestRunTest:
    """Tests for the run_test method."""

    @patch("src.autoqa.sandbox.runner.docker.from_env")
    def test_run_test_unsupported_language(self, mock_docker_from_env):
        """Test that unsupported language raises error."""
        mock_client = MagicMock()
        mock_client.version.return_value = {"Version": "20.10.0"}
        mock_docker_from_env.return_value = mock_client

        runner = TestRunner()

        test_code = "print('test')"

        with pytest.raises(TestRunnerError) as exc_info:
            runner.run_test(test_code, language="ruby")

        assert "Unsupported language" in str(exc_info.value)

    @patch("src.autoqa.sandbox.runner.docker.from_env")
    def test_run_test_empty_code(self, mock_docker_from_env):
        """Test that empty test code raises error."""
        mock_client = MagicMock()
        mock_client.version.return_value = {"Version": "20.10.0"}
        mock_docker_from_env.return_value = mock_client

        runner = TestRunner()

        with pytest.raises(TestRunnerError) as exc_info:
            runner.run_test("", language="python")

        assert "cannot be empty" in str(exc_info.value).lower()

    @patch("src.autoqa.sandbox.runner.docker.from_env")
    def test_run_test_python_success(self, mock_docker_from_env):
        """Test successful Python test execution."""
        # Setup mocks
        mock_client = MagicMock()
        mock_client.version.return_value = {"Version": "20.10.0"}
        mock_docker_from_env.return_value = mock_client

        mock_container = MagicMock()
        mock_container.id = "abc123def456"
        mock_container.status = "running"

        mock_client.images.pull.return_value = MagicMock()
        mock_client.containers.run.return_value = mock_container

        # Setup exec_run mock responses
        mock_container.exec_run.side_effect = [
            MagicMock(exit_code=0),  # mkdir
            MagicMock(exit_code=0),  # write file
            MagicMock(exit_code=0, output=b"passed"),  # test execution
        ]

        runner = TestRunner()
        test_code = "import pytest\n\ndef test_example():\n    assert True"

        result = runner.run_test(test_code, language="python")

        assert result["success"] is True
        assert result["exit_code"] == 0
        assert isinstance(result["duration"], float)
        assert result["container_id"] == "abc123def456"
        assert result["language"] == "python"

    @patch("src.autoqa.sandbox.runner.docker.from_env")
    def test_run_test_python_failure(self, mock_docker_from_env):
        """Test Python test execution with test failures."""
        mock_client = MagicMock()
        mock_client.version.return_value = {"Version": "20.10.0"}
        mock_docker_from_env.return_value = mock_client

        mock_container = MagicMock()
        mock_container.id = "abc123def456"
        mock_container.status = "running"

        mock_client.images.pull.return_value = MagicMock()
        mock_client.containers.run.return_value = mock_container

        # Setup exec_run to return failure
        mock_container.exec_run.side_effect = [
            MagicMock(exit_code=0),  # mkdir
            MagicMock(exit_code=0),  # write file
            MagicMock(exit_code=1, output=b"FAILED: test_example"),  # test fails
        ]

        runner = TestRunner()
        test_code = "def test_fail():\n    assert False"

        result = runner.run_test(test_code, language="python")

        assert result["success"] is False
        assert result["exit_code"] == 1
        assert "FAILED" in result["logs"]

    @patch("src.autoqa.sandbox.runner.docker.from_env")
    def test_run_test_javascript(self, mock_docker_from_env):
        """Test JavaScript test execution."""
        mock_client = MagicMock()
        mock_client.version.return_value = {"Version": "20.10.0"}
        mock_docker_from_env.return_value = mock_client

        mock_container = MagicMock()
        mock_container.id = "xyz789"
        mock_container.status = "running"

        mock_client.images.pull.return_value = MagicMock()
        mock_client.containers.run.return_value = mock_container

        mock_container.exec_run.side_effect = [
            MagicMock(exit_code=0),  # mkdir
            MagicMock(exit_code=0),  # write file
            MagicMock(exit_code=0, output=b"PASS"),  # jest output
        ]

        runner = TestRunner()
        test_code = "describe('test', () => { test('example', () => { expect(true).toBe(true); }); });"

        result = runner.run_test(test_code, language="javascript")

        assert result["success"] is True
        assert result["language"] == "javascript"
        assert result["exit_code"] == 0

    @patch("src.autoqa.sandbox.runner.docker.from_env")
    def test_run_test_with_timeout(self, mock_docker_from_env):
        """Test custom timeout handling."""
        mock_client = MagicMock()
        mock_client.version.return_value = {"Version": "20.10.0"}
        mock_docker_from_env.return_value = mock_client

        mock_container = MagicMock()
        mock_container.id = "timeout123"
        mock_container.status = "running"

        mock_client.images.pull.return_value = MagicMock()
        mock_client.containers.run.return_value = mock_container

        mock_container.exec_run.side_effect = [
            MagicMock(exit_code=0),  # mkdir
            MagicMock(exit_code=0),  # write file
            MagicMock(exit_code=124),  # timeout exit code
        ]

        runner = TestRunner()
        test_code = "import time; time.sleep(100)"

        result = runner.run_test(test_code, language="python", timeout=5)

        # The command would timeout but we're testing it doesn't crash
        mock_client.containers.run.assert_called_once()
        call_kwargs = mock_client.containers.run.call_args[1]
        assert call_kwargs["timeout"] == 5


class TestRunTestsBatch:
    """Tests for batch test execution."""

    @patch("src.autoqa.sandbox.runner.docker.from_env")
    def test_run_tests_batch_success(self, mock_docker_from_env):
        """Test successful batch test execution."""
        mock_client = MagicMock()
        mock_client.version.return_value = {"Version": "20.10.0"}
        mock_docker_from_env.return_value = mock_client

        mock_container = MagicMock()
        mock_container.id = "batch123"
        mock_container.status = "running"

        mock_client.images.pull.return_value = MagicMock()
        mock_client.containers.run.return_value = mock_container

        # Setup for 2 test cases (3 exec_run calls per test)
        mock_container.exec_run.side_effect = [
            MagicMock(exit_code=0),  # mkdir 1
            MagicMock(exit_code=0),  # write 1
            MagicMock(exit_code=0, output=b"PASS 1"),  # test 1
            MagicMock(exit_code=0),  # mkdir 2
            MagicMock(exit_code=0),  # write 2
            MagicMock(exit_code=0, output=b"PASS 2"),  # test 2
        ]

        runner = TestRunner()
        test_cases = [
            {"test_code": "def test_1(): assert True"},
            {"test_code": "def test_2(): assert 1 == 1"},
        ]

        results = runner.run_tests_batch(test_cases, language="python")

        assert len(results) == 2
        assert all(r["success"] for r in results)

    @patch("src.autoqa.sandbox.runner.docker.from_env")
    def test_run_tests_batch_partial_failure(self, mock_docker_from_env):
        """Test batch execution with some failures."""
        mock_client = MagicMock()
        mock_client.version.return_value = {"Version": "20.10.0"}
        mock_docker_from_env.return_value = mock_client

        mock_container = MagicMock()
        mock_container.id = "batch456"
        mock_container.status = "running"

        mock_client.images.pull.return_value = MagicMock()
        mock_client.containers.run.return_value = mock_container

        # First test passes, second fails
        mock_container.exec_run.side_effect = [
            MagicMock(exit_code=0),  # mkdir 1
            MagicMock(exit_code=0),  # write 1
            MagicMock(exit_code=0, output=b"PASS"),  # test 1
            MagicMock(exit_code=0),  # mkdir 2
            MagicMock(exit_code=0),  # write 2
            MagicMock(exit_code=1, output=b"FAILED"),  # test 2
        ]

        runner = TestRunner()
        test_cases = [
            {"test_code": "def test_pass(): assert True"},
            {"test_code": "def test_fail(): assert False"},
        ]

        results = runner.run_tests_batch(test_cases, language="python")

        assert len(results) == 2
        assert results[0]["success"] is True
        assert results[1]["success"] is False


class TestCleanup:
    """Tests for container cleanup."""

    @patch("src.autoqa.sandbox.runner.docker.from_env")
    def test_cleanup_all_containers(self, mock_docker_from_env):
        """Test cleanup of all containers."""
        mock_client = MagicMock()
        mock_client.version.return_value = {"Version": "20.10.0"}
        mock_docker_from_env.return_value = mock_client

        mock_container = MagicMock()
        mock_container.id = "cleanup123"
        mock_container.status = "running"

        mock_client.images.pull.return_value = MagicMock()
        mock_client.containers.run.return_value = mock_container
        mock_client.containers.get.return_value = mock_container

        mock_container.exec_run.side_effect = [
            MagicMock(exit_code=0),  # mkdir
            MagicMock(exit_code=0),  # write
            MagicMock(exit_code=0, output=b"PASS"),  # test
        ]

        runner = TestRunner()
        runner.run_test("def test(): pass", language="python")

        # Cleanup
        runner.cleanup_all_containers()

        # Verify stop and remove were called
        mock_container.stop.assert_called()
        mock_container.remove.assert_called_with(force=True)


class TestTestExecutionContext:
    """Tests for TestExecutionContext context manager."""

    @patch("src.autoqa.sandbox.runner.docker.from_env")
    def test_context_manager_success(self, mock_docker_from_env):
        """Test context manager usage."""
        mock_client = MagicMock()
        mock_client.version.return_value = {"Version": "20.10.0"}
        mock_docker_from_env.return_value = mock_client

        with TestExecutionContext() as runner:
            assert isinstance(runner, TestRunner)
            assert runner is not None

    @patch("src.autoqa.sandbox.runner.docker.from_env")
    def test_context_manager_cleanup(self, mock_docker_from_env):
        """Test that context manager calls cleanup on exit."""
        mock_client = MagicMock()
        mock_client.version.return_value = {"Version": "20.10.0"}
        mock_docker_from_env.return_value = mock_client

        mock_container = MagicMock()
        mock_container.id = "context123"
        mock_container.status = "running"

        mock_client.images.pull.return_value = MagicMock()
        mock_client.containers.run.return_value = mock_container
        mock_client.containers.get.return_value = mock_container

        mock_container.exec_run.side_effect = [
            MagicMock(exit_code=0),
            MagicMock(exit_code=0),
            MagicMock(exit_code=0, output=b"PASS"),
        ]

        with TestExecutionContext() as runner:
            runner.run_test("def test(): pass", language="python")

        # Verify cleanup was called (container was stopped and removed)
        mock_container.stop.assert_called()
        mock_container.remove.assert_called_with(force=True)


class TestLanguageConfigs:
    """Tests for language-specific configurations."""

    @patch("src.autoqa.sandbox.runner.docker.from_env")
    def test_python_config(self, mock_docker_from_env):
        """Test Python language configuration."""
        mock_client = MagicMock()
        mock_client.version.return_value = {"Version": "20.10.0"}
        mock_docker_from_env.return_value = mock_client

        runner = TestRunner()

        config = runner.language_configs["python"]

        assert config["image"] == "python:3.11-slim"
        assert config["test_command"] == "pytest"
        assert "pytest" in config["install_command"]

    @patch("src.autoqa.sandbox.runner.docker.from_env")
    def test_javascript_config(self, mock_docker_from_env):
        """Test JavaScript language configuration."""
        mock_client = MagicMock()
        mock_client.version.return_value = {"Version": "20.10.0"}
        mock_docker_from_env.return_value = mock_client

        runner = TestRunner()

        config = runner.language_configs["javascript"]

        assert config["image"] == "node:18-alpine"
        assert config["test_command"] == "npm"
        assert "jest" in config["install_command"]


class TestResultStructure:
    """Tests for the structure of execution results."""

    @patch("src.autoqa.sandbox.runner.docker.from_env")
    def test_result_structure_on_success(self, mock_docker_from_env):
        """Test that result has all expected fields on success."""
        mock_client = MagicMock()
        mock_client.version.return_value = {"Version": "20.10.0"}
        mock_docker_from_env.return_value = mock_client

        mock_container = MagicMock()
        mock_container.id = "result123"
        mock_container.status = "running"

        mock_client.images.pull.return_value = MagicMock()
        mock_client.containers.run.return_value = mock_container

        mock_container.exec_run.side_effect = [
            MagicMock(exit_code=0),
            MagicMock(exit_code=0),
            MagicMock(exit_code=0, output=b"Test passed"),
        ]

        runner = TestRunner()
        result = runner.run_test("def test(): pass", language="python")

        # Check required fields
        required_fields = {"success", "exit_code", "logs", "duration", "container_id", "language"}
        assert all(field in result for field in required_fields)

        # Check field types
        assert isinstance(result["success"], bool)
        assert isinstance(result["exit_code"], int)
        assert isinstance(result["logs"], str)
        assert isinstance(result["duration"], float)
        assert isinstance(result["container_id"], str)
        assert isinstance(result["language"], str)
