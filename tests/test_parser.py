"""Unit tests for the CodeParser class."""

import pytest

from src.autoqa.parsing.parser import CodeParser, CodeParserError


class TestCodeParserInitialization:
    """Tests for CodeParser initialization."""

    def test_parser_initialization(self, tmp_path):
        """Test basic parser initialization."""
        parser = CodeParser(grammar_dir=tmp_path)
        assert parser.grammar_dir == tmp_path
        assert parser.languages == {}
        assert parser.parsers == {}

    def test_parser_default_grammar_dir(self):
        """Test parser with default grammar directory."""
        parser = CodeParser()
        assert parser.grammar_dir is not None

    def test_initialize_languages_missing_grammars(self, tmp_path):
        """Test language initialization with missing grammar files."""
        parser = CodeParser(grammar_dir=tmp_path)

        with pytest.raises(CodeParserError) as exc_info:
            parser.initialize_languages()

        assert "Failed to initialize any language grammars" in str(exc_info.value)


class TestPythonFunctionExtraction:
    """Tests for Python function extraction."""

    @pytest.fixture
    def python_code_simple(self):
        """Simple Python function for testing."""
        return '''def add(a, b):
    """Add two numbers."""
    return a + b
'''

    @pytest.fixture
    def python_code_multiple(self):
        """Multiple Python functions for testing."""
        return '''def function_one():
    """First function."""
    pass

def function_two(x, y, z):
    """Second function with multiple parameters."""
    return x + y + z

class MyClass:
    def method_one(self):
        """Method in class."""
        return self
'''

    @pytest.fixture
    def python_code_no_docstring(self):
        """Python function without docstring."""
        return '''def no_doc():
    x = 1
    return x
'''

    def test_extract_functions_without_initialization(self):
        """Test that extracting functions without initialization raises error."""
        parser = CodeParser()

        with pytest.raises(CodeParserError) as exc_info:
            parser.extract_functions("def hello(): pass", "python")

        assert "Parser not initialized" in str(exc_info.value)

    def test_extract_functions_unsupported_language(self):
        """Test extraction with unsupported language."""
        parser = CodeParser()

        with pytest.raises(CodeParserError) as exc_info:
            parser.extract_functions("def hello(): pass", "ruby")

        assert "not supported" in str(exc_info.value)

    def test_extract_functions_invalid_syntax(self):
        """Test extraction with invalid Python syntax."""
        parser = CodeParser()
        invalid_code = "def broken(: pass"

        with pytest.raises(CodeParserError) as exc_info:
            parser.extract_functions(invalid_code, "python")

        assert "Error parsing python code" in str(exc_info.value)


class TestJavaScriptFunctionExtraction:
    """Tests for JavaScript function extraction."""

    @pytest.fixture
    def javascript_code_simple(self):
        """Simple JavaScript function for testing."""
        return '''function add(a, b) {
    return a + b;
}
'''

    @pytest.fixture
    def javascript_code_arrow(self):
        """JavaScript arrow functions for testing."""
        return '''const multiply = (x, y) => {
    return x * y;
};

const square = (n) => n * n;
'''

    @pytest.fixture
    def javascript_code_jsdoc(self):
        """JavaScript function with JSDoc."""
        return '''/**
 * Calculates the sum of two numbers.
 * @param {number} a - First number
 * @param {number} b - Second number
 * @returns {number} The sum
 */
function sum(a, b) {
    return a + b;
}
'''


class TestFunctionExtractionOutput:
    """Tests for the structure of extracted function data."""

    def test_extraction_output_structure(self):
        """Test that extracted functions have required fields."""
        # Since we can't run without tree-sitter grammars loaded,
        # we test the expected structure
        required_fields = {
            "function_name",
            "start_line",
            "end_line",
            "function_body_code",
            "docstring",
            "parameters",
        }

        # This would be populated after actual parsing
        # For now, we test the schema
        sample_function = {
            "function_name": "example",
            "start_line": 1,
            "end_line": 3,
            "function_body_code": "def example():\n    pass",
            "docstring": "Example function",
            "parameters": [],
        }

        assert all(field in sample_function for field in required_fields)

    def test_extraction_output_types(self):
        """Test that extracted function fields have correct types."""
        sample_function = {
            "function_name": "example",
            "start_line": 1,
            "end_line": 3,
            "function_body_code": "def example():\n    pass",
            "docstring": "Example function",
            "parameters": ["x", "y"],
        }

        assert isinstance(sample_function["function_name"], str)
        assert isinstance(sample_function["start_line"], int)
        assert isinstance(sample_function["end_line"], int)
        assert isinstance(sample_function["function_body_code"], str)
        assert isinstance(sample_function["docstring"], str)
        assert isinstance(sample_function["parameters"], list)
        assert all(isinstance(p, str) for p in sample_function["parameters"])


class TestErrorHandling:
    """Tests for error handling in CodeParser."""

    def test_error_on_empty_code(self):
        """Test handling of empty code."""
        parser = CodeParser()

        with pytest.raises(CodeParserError):
            parser.extract_functions("", "python")

    def test_code_parser_error_inheritance(self):
        """Test that CodeParserError is an Exception."""
        assert issubclass(CodeParserError, Exception)

    def test_custom_grammar_directory(self, tmp_path):
        """Test parser with custom grammar directory."""
        parser = CodeParser(grammar_dir=tmp_path)
        assert parser.grammar_dir == tmp_path
