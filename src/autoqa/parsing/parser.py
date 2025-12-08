"""Robust code parser using tree-sitter for multiple languages."""

import re
from pathlib import Path
from typing import Any, Optional

from loguru import logger

try:
    import tree_sitter
    from tree_sitter import Language, Parser
except ImportError:
    raise ImportError(
        "tree-sitter is not installed. Install it with: pip install tree-sitter"
    )


class CodeParserError(Exception):
    """Custom exception for CodeParser errors."""

    pass


class CodeParser:
    """Robust code parser using tree-sitter for AST analysis."""

    SUPPORTED_LANGUAGES = {"python", "javascript"}
    GRAMMAR_DIR = Path(__file__).parent.parent.parent.parent / "grammars"

    def __init__(self, grammar_dir: Optional[Path] = None) -> None:
        """Initialize CodeParser.

        Args:
            grammar_dir: Path to directory containing tree-sitter .so grammar files.
                        Defaults to /grammars folder at project root.

        Raises:
            CodeParserError: If grammar directory doesn't exist or is invalid.
        """
        self.grammar_dir = grammar_dir or self.GRAMMAR_DIR
        self.languages: dict[str, Language] = {}
        self.parsers: dict[str, Parser] = {}
        self._file_contents: dict[str, bytes] = {}

        if not self.grammar_dir.exists():
            logger.warning(
                f"Grammar directory does not exist: {self.grammar_dir}. "
                "Creating it. You need to add tree-sitter grammar .so files."
            )
            self.grammar_dir.mkdir(parents=True, exist_ok=True)

        logger.info(f"CodeParser initialized with grammar_dir: {self.grammar_dir}")

    def initialize_languages(self) -> dict[str, bool]:
        """Load tree-sitter grammar files for supported languages.

        Attempts to load .so grammar files from the grammars directory.
        Returns status for each language.

        Returns:
            Dictionary mapping language names to initialization status (True = success).

        Raises:
            CodeParserError: If no grammars are found and languages cannot be initialized.
        """
        results = {}
        errors = []

        for language in self.SUPPORTED_LANGUAGES:
            try:
                grammar_path = self.grammar_dir / f"tree-sitter-{language}.so"

                if not grammar_path.exists():
                    logger.warning(f"Grammar file not found for {language}: {grammar_path}")
                    results[language] = False
                    errors.append(f"Grammar file not found: {grammar_path}")
                    continue

                # Load the language library
                try:
                    language_lib = Language(str(grammar_path), language)
                    self.languages[language] = language_lib
                    self.parsers[language] = Parser()
                    self.parsers[language].set_language(language_lib)
                    results[language] = True
                    logger.info(f"Successfully loaded grammar for {language}")
                except Exception as e:
                    logger.error(f"Failed to load grammar for {language}: {str(e)}")
                    results[language] = False
                    errors.append(f"Failed to load {language}: {str(e)}")

            except Exception as e:
                logger.error(f"Unexpected error loading {language}: {str(e)}")
                results[language] = False
                errors.append(f"Unexpected error for {language}: {str(e)}")

        if not any(results.values()):
            error_msg = "Failed to initialize any language grammars:\n" + "\n".join(errors)
            logger.error(error_msg)
            raise CodeParserError(error_msg)

        logger.info(f"Language initialization complete: {results}")
        return results

    def extract_functions(
        self, file_content: str, language: str
    ) -> list[dict[str, Any]]:
        """Parse code and extract function definitions.

        Args:
            file_content: The source code as a string.
            language: Programming language ('python' or 'javascript').

        Returns:
            List of dictionaries containing:
                - function_name (str): Name of the function
                - start_line (int): Starting line number (1-indexed)
                - end_line (int): Ending line number (1-indexed)
                - function_body_code (str): Complete function source code
                - docstring (str): Function docstring/documentation (if present)
                - parameters (list): Function parameters

        Raises:
            CodeParserError: If language is not supported or parsing fails.
        """
        language = language.lower()

        if language not in self.SUPPORTED_LANGUAGES:
            raise CodeParserError(
                f"Language '{language}' not supported. "
                f"Supported: {', '.join(self.SUPPORTED_LANGUAGES)}"
            )

        if language not in self.parsers:
            raise CodeParserError(
                f"Parser not initialized for '{language}'. "
                "Call initialize_languages() first."
            )

        try:
            # Parse the code
            file_bytes = file_content.encode("utf-8")
            self._file_contents[language] = file_bytes
            tree = self.parsers[language].parse(file_bytes)

            # Extract functions based on language
            if language == "python":
                functions = self._extract_python_functions(file_content, tree)
            elif language == "javascript":
                functions = self._extract_javascript_functions(file_content, tree)
            else:
                functions = []

            logger.info(f"Successfully extracted {len(functions)} functions from {language} code")
            return functions

        except CodeParserError:
            raise
        except Exception as e:
            error_msg = (
                f"Error parsing {language} code: {str(e)}. "
                "Ensure the code is syntactically valid."
            )
            logger.error(error_msg)
            raise CodeParserError(error_msg) from e

    def _extract_python_functions(
        self, file_content: str, tree: Any
    ) -> list[dict[str, Any]]:
        """Extract function definitions from Python AST.

        Args:
            file_content: The source code as a string.
            tree: The parsed tree-sitter tree.

        Returns:
            List of function dictionaries.
        """
        functions = []
        lines = file_content.split("\n")

        def visit(node: Any) -> None:
            """Recursively visit AST nodes."""
            if node.type == "function_definition":
                try:
                    func_data = self._parse_python_function(node, lines)
                    functions.append(func_data)
                except Exception as e:
                    logger.warning(f"Failed to parse function node: {str(e)}")

            for child in node.children:
                visit(child)

        visit(tree.root_node)
        return functions

    def _parse_python_function(
        self, node: Any, lines: list[str]
    ) -> dict[str, Any]:
        """Parse a Python function definition node.

        Args:
            node: The function_definition node from tree-sitter.
            lines: List of source code lines.

        Returns:
            Dictionary with function metadata.
        """
        start_line = node.start_point[0] + 1
        end_line = node.end_point[0] + 1

        # Extract function name
        function_name = ""
        docstring = ""
        parameters = []

        for child in node.children:
            if child.type == "identifier":
                function_name = lines[child.start_point[0]][
                    child.start_point[1] : child.end_point[1]
                ]
            elif child.type == "parameters":
                parameters = self._extract_parameters(child, lines)
            elif child.type == "block":
                # Extract docstring if present
                docstring = self._extract_docstring(child, lines)

        # Get the complete function body code
        function_body_code = "\n".join(lines[start_line - 1 : end_line])

        return {
            "function_name": function_name,
            "start_line": start_line,
            "end_line": end_line,
            "function_body_code": function_body_code,
            "docstring": docstring,
            "parameters": parameters,
        }

    def _extract_javascript_functions(
        self, file_content: str, tree: Any
    ) -> list[dict[str, Any]]:
        """Extract function definitions from JavaScript AST.

        Args:
            file_content: The source code as a string.
            tree: The parsed tree-sitter tree.

        Returns:
            List of function dictionaries.
        """
        functions = []
        lines = file_content.split("\n")

        def visit(node: Any) -> None:
            """Recursively visit AST nodes."""
            if node.type in ("function_declaration", "function"):
                try:
                    func_data = self._parse_javascript_function(node, lines)
                    functions.append(func_data)
                except Exception as e:
                    logger.warning(f"Failed to parse function node: {str(e)}")
            elif node.type == "arrow_function":
                try:
                    func_data = self._parse_javascript_arrow_function(node, lines)
                    functions.append(func_data)
                except Exception as e:
                    logger.warning(f"Failed to parse arrow function node: {str(e)}")

            for child in node.children:
                visit(child)

        visit(tree.root_node)
        return functions

    def _parse_javascript_function(
        self, node: Any, lines: list[str]
    ) -> dict[str, Any]:
        """Parse a JavaScript function declaration node.

        Args:
            node: The function_declaration node from tree-sitter.
            lines: List of source code lines.

        Returns:
            Dictionary with function metadata.
        """
        start_line = node.start_point[0] + 1
        end_line = node.end_point[0] + 1

        function_name = ""
        docstring = ""
        parameters = []

        for child in node.children:
            if child.type == "identifier":
                function_name = lines[child.start_point[0]][
                    child.start_point[1] : child.end_point[1]
                ]
            elif child.type == "formal_parameters":
                parameters = self._extract_javascript_parameters(child, lines)

        # Extract JSDoc or inline comments as docstring
        docstring = self._extract_javascript_docstring(node, lines)

        function_body_code = "\n".join(lines[start_line - 1 : end_line])

        return {
            "function_name": function_name,
            "start_line": start_line,
            "end_line": end_line,
            "function_body_code": function_body_code,
            "docstring": docstring,
            "parameters": parameters,
        }

    def _parse_javascript_arrow_function(
        self, node: Any, lines: list[str]
    ) -> dict[str, Any]:
        """Parse a JavaScript arrow function node.

        Args:
            node: The arrow_function node from tree-sitter.
            lines: List of source code lines.

        Returns:
            Dictionary with function metadata.
        """
        start_line = node.start_point[0] + 1
        end_line = node.end_point[0] + 1

        parameters = []
        for child in node.children:
            if child.type == "formal_parameters":
                parameters = self._extract_javascript_parameters(child, lines)

        # Try to extract function name from parent assignment or variable declaration
        function_name = "anonymous_arrow"

        function_body_code = "\n".join(lines[start_line - 1 : end_line])
        docstring = ""

        return {
            "function_name": function_name,
            "start_line": start_line,
            "end_line": end_line,
            "function_body_code": function_body_code,
            "docstring": docstring,
            "parameters": parameters,
        }

    def _extract_parameters(self, param_node: Any, lines: list[str]) -> list[str]:
        """Extract parameter names from a parameters node.

        Args:
            param_node: The parameters node from tree-sitter.
            lines: List of source code lines.

        Returns:
            List of parameter names.
        """
        parameters = []
        try:
            for child in param_node.children:
                if child.type == "identifier":
                    param_name = lines[child.start_point[0]][
                        child.start_point[1] : child.end_point[1]
                    ]
                    parameters.append(param_name)
        except Exception as e:
            logger.warning(f"Error extracting parameters: {str(e)}")

        return parameters

    def _extract_javascript_parameters(self, param_node: Any, lines: list[str]) -> list[str]:
        """Extract parameter names from JavaScript formal parameters node.

        Args:
            param_node: The formal_parameters node from tree-sitter.
            lines: List of source code lines.

        Returns:
            List of parameter names.
        """
        parameters = []
        try:
            for child in param_node.children:
                if child.type == "identifier":
                    param_name = lines[child.start_point[0]][
                        child.start_point[1] : child.end_point[1]
                    ]
                    parameters.append(param_name)
        except Exception as e:
            logger.warning(f"Error extracting JavaScript parameters: {str(e)}")

        return parameters

    def _extract_docstring(self, block_node: Any, lines: list[str]) -> str:
        """Extract docstring from a Python function block.

        Args:
            block_node: The block node from tree-sitter.
            lines: List of source code lines.

        Returns:
            Docstring content or empty string if not found.
        """
        try:
            for child in block_node.children:
                if child.type == "expression_statement":
                    for expr_child in child.children:
                        if expr_child.type == "string":
                            docstring_text = lines[expr_child.start_point[0]][
                                expr_child.start_point[1] : expr_child.end_point[1]
                            ]
                            # Remove quotes
                            return docstring_text.strip('\'"')
        except Exception as e:
            logger.debug(f"Could not extract docstring: {str(e)}")

        return ""

    def _extract_javascript_docstring(self, func_node: Any, lines: list[str]) -> str:
        """Extract JSDoc/comment docstring from a JavaScript function.

        Args:
            func_node: The function node from tree-sitter.
            lines: List of source code lines.

        Returns:
            Docstring content or empty string if not found.
        """
        try:
            start_line = func_node.start_point[0]
            # Check previous lines for JSDoc comments
            for i in range(max(0, start_line - 10), start_line):
                if i < len(lines):
                    line = lines[i].strip()
                    if line.startswith("/**") or line.startswith("/*"):
                        # Found potential JSDoc, collect until end
                        jsdoc_lines = []
                        for j in range(i, min(start_line, len(lines))):
                            jsdoc_lines.append(lines[j])
                            if "*/" in lines[j]:
                                break
                        return "\n".join(jsdoc_lines)
        except Exception as e:
            logger.debug(f"Could not extract JavaScript docstring: {str(e)}")

        return ""
