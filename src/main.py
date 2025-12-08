#!/usr/bin/env python3
"""CLI entry point for AutoQA - Automated test generator.

This module provides the command-line interface for generating unit tests
from any GitHub repository or local codebase.

Usage:
    python -m src.main --repo_url <url> --output_dir <dir> --language <lang>
    python -m src.main --repo_url <url> --language python
"""

import argparse
import os
import shutil
import tempfile
from pathlib import Path
from typing import Optional

from loguru import logger

from autoqa.generation.agent import TestGenerationAgent
from autoqa.parsing.parser import CodeParser, CodeParserError
from autoqa.rag_engine.rag_engine import RAGEngine

# Configure loguru for CLI output
logger.remove()
logger.add(
    lambda msg: print(msg, end=""),
    format="<level>{time:HH:mm:ss}</level> | <level>{level: <8}</level> | {message}",
    level="INFO",
)


class TestGenerator:
    """Main test generation orchestrator."""

    SUPPORTED_LANGUAGES = {"python", "javascript"}
    LANGUAGE_EXTENSIONS = {
        "python": [".py"],
        "javascript": [".js", ".ts"],
    }

    def __init__(
        self,
        language: str = "python",
        output_dir: Path = None,
        provider: str = "openai",
        model: Optional[str] = None,
        aws_profile: Optional[str] = None,
        aws_region: Optional[str] = None,
    ):
        """Initialize TestGenerator.

        Args:
            language: Target programming language ('python' or 'javascript')
            output_dir: Directory to save generated tests
            provider: LLM provider ('openai' or 'bedrock')
            model: Model name (provider-specific)
            aws_profile: AWS profile for SSO (Bedrock only)
            aws_region: AWS region (Bedrock only)
        """
        self.language = language.lower()
        self.output_dir = output_dir or Path("./generated_tests")
        self.parser = CodeParser()
        self.rag_engine = RAGEngine()
        self.test_agent = TestGenerationAgent(
            provider=provider,
            model=model,
            aws_profile=aws_profile,
            aws_region=aws_region,
        )

        if self.language not in self.SUPPORTED_LANGUAGES:
            raise ValueError(
                f"Unsupported language: {self.language}. "
                f"Supported: {', '.join(self.SUPPORTED_LANGUAGES)}"
            )

        # Initialize parser languages
        init_results = self.parser.initialize_languages()
        if not init_results.get(self.language):
            logger.warning(
                f"Parser not fully initialized for {self.language}. "
                "Some grammars may be missing."
            )

        # Create output directory
        self.output_dir.mkdir(parents=True, exist_ok=True)
        logger.info(f"Output directory: {self.output_dir}")

    def process_repository(self, repo_path: Path) -> dict:
        """Process all code files in a repository.

        Walks through the repository, finds all files matching the target
        language extension, extracts functions, indexes them with RAG,
        and generates test cases.

        Args:
            repo_path: Path to the repository root directory

        Returns:
            Dictionary containing:
                - files_processed: Number of source files processed
                - functions_found: Total number of functions extracted
                - test_files_generated: Number of test files created
                - errors: List of errors encountered
        """
        results = {
            "files_processed": 0,
            "functions_found": 0,
            "test_files_generated": 0,
            "errors": [],
        }

        repo_path = Path(repo_path)

        if not repo_path.exists():
            raise FileNotFoundError(f"Repository path not found: {repo_path}")

        logger.info(f"Processing repository: {repo_path}")
        logger.info(f"Target language: {self.language}")

        # Get all code files matching target language
        code_files = self._find_code_files(repo_path)

        if not code_files:
            logger.warning(f"No {self.language} files found in {repo_path}")
            return results

        logger.info(f"Found {len(code_files)} source files to process")

        # Process each code file
        for source_file in code_files:
            try:
                self._process_file(source_file, repo_path, results)
            except Exception as e:
                error_msg = f"Error processing {source_file}: {str(e)}"
                logger.error(error_msg)
                results["errors"].append(error_msg)
                continue

        logger.info(
            f"\nProcessing complete:\n"
            f"  Files processed: {results['files_processed']}\n"
            f"  Functions found: {results['functions_found']}\n"
            f"  Test files generated: {results['test_files_generated']}\n"
            f"  Errors: {len(results['errors'])}"
        )

        return results

    def _find_code_files(self, root_path: Path) -> list[Path]:
        """Find all code files matching target language in directory tree.

        Args:
            root_path: Root directory to search

        Returns:
            List of Path objects for matching code files
        """
        code_files = []
        extensions = set(self.LANGUAGE_EXTENSIONS[self.language])

        # Walk through directory tree
        for dirpath, dirnames, filenames in os.walk(root_path):
            # Skip common unneeded directories
            skip_dirs = {".git", ".venv", "venv", "node_modules", ".pytest_cache", "__pycache__"}
            dirnames[:] = [d for d in dirnames if d not in skip_dirs]

            for filename in filenames:
                if any(filename.endswith(ext) for ext in extensions):
                    file_path = Path(dirpath) / filename
                    code_files.append(file_path)

        return sorted(code_files)

    def _process_file(self, file_path: Path, repo_path: Path, results: dict) -> None:
        """Process a single source file.

        Reads the file, extracts functions, indexes them with RAG,
        and generates test cases.

        Args:
            file_path: Path to the source file
            repo_path: Root path of the repository (for relative path calculation)
            results: Results dictionary to update
        """
        logger.info(f"Processing: {file_path.relative_to(repo_path)}")

        # Read file content
        try:
            file_content = file_path.read_text(encoding="utf-8")
        except UnicodeDecodeError as e:
            logger.warning(f"Skipping {file_path} (encoding error): {e}")
            return

        if not file_content.strip():
            logger.debug(f"Skipping empty file: {file_path}")
            return

        # Extract functions using CodeParser
        try:
            functions = self.parser.extract_functions(file_content, self.language)
        except CodeParserError as e:
            logger.warning(f"Parse error in {file_path}: {e}")
            functions = []

        if not functions:
            logger.debug(f"No functions found in {file_path}")
            results["files_processed"] += 1
            return

        logger.debug(f"Found {len(functions)} functions")
        results["files_processed"] += 1
        results["functions_found"] += len(functions)

        # Index functions with RAG engine (gracefully handle if not implemented)
        try:
            self.rag_engine.index_code(functions)
        except NotImplementedError:
            logger.debug("RAG engine not yet implemented, continuing without indexing")

        # Generate test file name based on source file structure
        test_file_path = self._get_test_file_path(file_path, repo_path)

        # Create test directory if needed
        test_file_path.parent.mkdir(parents=True, exist_ok=True)

        # Generate tests for each function
        test_code_parts = []
        test_code_parts.append(self._generate_test_header())

        for function in functions:
            try:
                test_code = self._generate_test_for_function(function)
                test_code_parts.append(test_code)
            except Exception as e:
                logger.warning(f"Failed to generate test for function: {e}")
                continue

        # Write test file
        if len(test_code_parts) > 1:  # More than just header
            full_test_code = "\n\n".join(test_code_parts)
            test_file_path.write_text(full_test_code, encoding="utf-8")
            logger.info(f"Generated: {test_file_path.relative_to(self.output_dir)}")
            results["test_files_generated"] += 1
        else:
            logger.debug(f"No test code generated for {file_path}")

    def _get_test_file_path(self, source_file: Path, repo_path: Path) -> Path:
        """Calculate output path for test file mirroring source structure.

        Args:
            source_file: Path to source file
            repo_path: Root of repository

        Returns:
            Path where test file should be written
        """
        # Get relative path from repo root
        relative_path = source_file.relative_to(repo_path)

        # Convert to test file name
        if self.language == "python":
            # my_module.py -> test_my_module.py
            test_name = f"test_{source_file.stem}.py"
        else:
            # my_module.js -> test_my_module.js
            test_name = f"test_{source_file.stem}.{source_file.suffix.lstrip('.')}"

        # Mirror directory structure under output_dir
        test_dir = self.output_dir / relative_path.parent
        return test_dir / test_name

    def _generate_test_header(self) -> str:
        """Generate header/imports for test file.

        Returns:
            Test file header string
        """
        if self.language == "python":
            return (
                "\"\"\"Auto-generated test suite.\n"
                "\n"
                "This file contains automated unit tests generated by AutoQA.\n"
                "Review and customize as needed for your test requirements.\n"
                "\"\"\"\n"
                "\n"
                "import pytest\n"
                "from unittest.mock import patch, MagicMock, Mock"
            )
        else:  # javascript
            return (
                "/**\n"
                " * Auto-generated test suite.\n"
                " *\n"
                " * This file contains automated unit tests generated by AutoQA.\n"
                " * Review and customize as needed for your test requirements.\n"
                " */\n"
                "\n"
                "const { describe, test, expect, jest, beforeEach, afterEach } = require('@jest/globals');"
            )

    def _generate_test_for_function(self, function: dict) -> str:
        """Generate test code for a single function using LLM.

        Args:
            function: Function metadata dict from CodeParser

        Returns:
            Generated test code string
        """
        try:
            # Use the LLM agent to generate real tests
            context = "Repository-wide dependencies and imports will be analyzed for context."
            test_code = self.test_agent.generate_test_for_chunk(
                chunk=function,
                context=context,
                language=self.language
            )
            return test_code
        except Exception as e:
            logger.warning(f"LLM generation failed for {function.get('function_name')}: {e}")
            # Fallback to stub generation if LLM fails
            func_name = function.get("function_name", "unknown")
            parameters = function.get("parameters", [])
            docstring = function.get("docstring", "")
            
            if self.language == "python":
                return self._generate_python_stub(func_name, parameters, docstring)
            else:
                return self._generate_javascript_stub(func_name, parameters, docstring)

    def _generate_python_stub(self, func_name: str, parameters: list, docstring: str) -> str:
        """Generate Python pytest test stub (fallback).

        Args:
            func_name: Function name
            parameters: List of parameter names
            docstring: Function docstring

        Returns:
            Generated Python test stub
        """
        test_func_name = f"test_{func_name}"
        params_str = ", ".join(parameters) if parameters else "no parameters"

        test_code = f'''def {test_func_name}():
    """Test {func_name} with happy path.
    
    Function: {func_name}({params_str})
    """
    # TODO: Implement test case
    # This is a placeholder test. Customize it based on the function's behavior.
    pass


def {test_func_name}_with_edge_cases():
    """Test {test_func_name} edge cases."""
    # TODO: Implement edge case testing
    pass


def {test_func_name}_error_handling():
    """Test {test_func_name} error handling."""
    # TODO: Implement error handling tests
    pass'''

        return test_code

    def _generate_javascript_stub(self, func_name: str, parameters: list, docstring: str) -> str:
        """Generate JavaScript Jest test stub (fallback).

        Args:
            func_name: Function name
            parameters: List of parameter names
            docstring: Function docstring

        Returns:
            Generated JavaScript test stub
        """
        params_str = ", ".join(parameters) if parameters else "no parameters"

        test_code = f'''describe('{func_name}', () => {{
  test('should handle happy path', () => {{
    // TODO: Implement test case
    // Function: {func_name}({params_str})
    expect(true).toBe(true);
  }});

  test('should handle edge cases', () => {{
    // TODO: Implement edge case testing
    expect(true).toBe(true);
  }});

  test('should handle errors', () => {{
    // TODO: Implement error handling tests
    expect(true).toBe(true);
  }});
}});'''

        return test_code


def clone_repository(repo_url: str, temp_dir: Optional[Path] = None) -> Path:
    """Clone a GitHub repository to a temporary directory.

    Args:
        repo_url: GitHub repository URL (HTTPS or SSH)
        temp_dir: Optional temporary directory to use

    Returns:
        Path to cloned repository

    Raises:
        RuntimeError: If git clone fails
    """
    import subprocess

    if temp_dir is None:
        temp_dir = Path(tempfile.mkdtemp(prefix="autoqa_"))
    else:
        temp_dir = Path(temp_dir)

    logger.info(f"Cloning repository: {repo_url}")

    try:
        result = subprocess.run(
            ["git", "clone", repo_url, str(temp_dir)],
            capture_output=True,
            text=True,
            timeout=60,
        )

        if result.returncode != 0:
            raise RuntimeError(
                f"Git clone failed:\n{result.stderr}"
            )

        logger.info(f"Repository cloned to: {temp_dir}")
        return temp_dir

    except FileNotFoundError as e:
        raise RuntimeError(
            "git is not installed. Install it from https://git-scm.com/"
        ) from e
    except subprocess.TimeoutExpired as e:
        raise RuntimeError("Repository clone timed out (>60s)") from e


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="AutoQA: Automated test generator for GitHub repositories",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python -m src.main --repo_url https://github.com/user/repo --language python\n"
            "  python -m src.main --repo_url https://github.com/user/repo --output_dir ./my_tests --language javascript"
        ),
    )

    parser.add_argument(
        "--repo_url",
        type=str,
        required=True,
        help="GitHub repository URL (HTTPS or SSH format)",
    )

    parser.add_argument(
        "--output_dir",
        type=Path,
        default=Path("./generated_tests"),
        help="Directory to save generated tests (default: ./generated_tests)",
    )

    parser.add_argument(
        "--language",
        type=str,
        choices=["python", "javascript"],
        default="python",
        help="Target programming language (default: python)",
    )

    parser.add_argument(
        "--provider",
        type=str,
        choices=["openai", "bedrock"],
        default="openai",
        help="LLM provider (default: openai)",
    )

    parser.add_argument(
        "--model",
        type=str,
        default=None,
        help="Model name. OpenAI: gpt-4, gpt-3.5-turbo. Bedrock: us.anthropic.claude-sonnet-4-20250514-v1:0",
    )

    parser.add_argument(
        "--aws-profile",
        type=str,
        default=None,
        help="AWS profile name for SSO (Bedrock only)",
    )

    parser.add_argument(
        "--aws-region",
        type=str,
        default=None,
        help="AWS region for Bedrock (default: us-east-1)",
    )

    parser.add_argument(
        "--temp_dir",
        type=Path,
        default=None,
        help="Temporary directory for cloning (auto-created if not specified)",
    )

    parser.add_argument(
        "--keep_repo",
        action="store_true",
        help="Keep cloned repository after test generation",
    )

    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose logging",
    )

    args = parser.parse_args()

    # Adjust logging level
    if args.verbose:
        logger.remove()
        logger.add(
            lambda msg: print(msg, end=""),
            format="<level>{time:HH:mm:ss}</level> | <level>{level: <8}</level> | {message}",
            level="DEBUG",
        )

    try:
        logger.info("=" * 80)
        logger.info("AutoQA - Automated Test Generator")
        logger.info("=" * 80)

        # Clone repository
        repo_path = clone_repository(args.repo_url, args.temp_dir)

        # Initialize test generator
        generator = TestGenerator(
            language=args.language,
            output_dir=args.output_dir,
            provider=args.provider,
            model=args.model,
            aws_profile=args.aws_profile,
            aws_region=args.aws_region,
        )

        # Process repository
        generator.process_repository(repo_path)

        logger.info("=" * 80)
        logger.info("Test generation completed successfully!")
        logger.info("=" * 80)

        # Cleanup temporary directory if requested
        if not args.keep_repo:
            logger.info(f"Cleaning up temporary directory: {repo_path}")
            shutil.rmtree(repo_path, ignore_errors=True)
        else:
            logger.info(f"Repository kept at: {repo_path}")

        return 0

    except KeyboardInterrupt:
        logger.warning("\nInterrupted by user")
        return 130
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        logger.debug("Stack trace:", exc_info=True)
        return 1


if __name__ == "__main__":
    exit(main())
