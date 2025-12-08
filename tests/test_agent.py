"""Unit tests for the TestGenerationAgent."""

import pytest
from unittest.mock import MagicMock, patch, PropertyMock

from src.autoqa.generation.agent import TestGenerationAgent, TestGenerationChain


class TestTestGenerationAgentInitialization:
    """Tests for TestGenerationAgent initialization."""

    @patch("src.autoqa.generation.agent.ChatOpenAI")
    def test_agent_initialization_default(self, mock_openai):
        """Test agent initialization with default parameters."""
        mock_openai_instance = MagicMock()
        mock_openai.return_value = mock_openai_instance

        agent = TestGenerationAgent()

        assert agent.model == "gpt-4"
        assert agent.temperature == 0.3
        assert agent.max_tokens == 4096
        mock_openai.assert_called_once()

    @patch("src.autoqa.generation.agent.ChatOpenAI")
    def test_agent_initialization_custom_params(self, mock_openai):
        """Test agent initialization with custom parameters."""
        mock_openai_instance = MagicMock()
        mock_openai.return_value = mock_openai_instance

        agent = TestGenerationAgent(
            model="gpt-3.5-turbo",
            temperature=0.5,
            max_tokens=2048,
        )

        assert agent.model == "gpt-3.5-turbo"
        assert agent.temperature == 0.5
        assert agent.max_tokens == 2048

    @patch("src.autoqa.generation.agent.ChatOpenAI")
    def test_agent_initialization_openai_error(self, mock_openai):
        """Test agent initialization handles OpenAI errors."""
        mock_openai.side_effect = Exception("API key not found")

        with pytest.raises(ValueError) as exc_info:
            TestGenerationAgent()

        assert "Failed to initialize OpenAI client" in str(exc_info.value)

    @patch("src.autoqa.generation.agent.ChatOpenAI")
    def test_prompt_template_creation(self, mock_openai):
        """Test that prompt template is created correctly."""
        mock_openai_instance = MagicMock()
        mock_openai.return_value = mock_openai_instance

        agent = TestGenerationAgent()

        assert agent.prompt_template is not None
        assert "Senior QA Engineer" in agent.prompt_template.template
        assert "{language}" in agent.prompt_template.template
        assert "{test_framework}" in agent.prompt_template.template
        assert "{target_function_code}" in agent.prompt_template.template
        assert "{related_context}" in agent.prompt_template.template

    @patch("src.autoqa.generation.agent.ChatOpenAI")
    def test_chain_creation(self, mock_openai):
        """Test that LangChain chain is created."""
        mock_openai_instance = MagicMock()
        mock_openai.return_value = mock_openai_instance

        agent = TestGenerationAgent()

        assert agent.chain is not None


class TestGenerateTestForChunk:
    """Tests for the generate_test_for_chunk method."""

    @patch("src.autoqa.generation.agent.ChatOpenAI")
    def test_generate_test_basic(self, mock_openai):
        """Test basic test generation for a simple function."""
        # Setup mock
        mock_openai_instance = MagicMock()
        mock_openai.return_value = mock_openai_instance

        # Create a mock response
        mock_response = MagicMock()
        mock_response.content = "import pytest\n\ndef test_add():\n    assert add(1, 1) == 2"
        mock_openai_instance.__or__.return_value.invoke.return_value = mock_response

        agent = TestGenerationAgent()
        agent.chain.invoke = MagicMock(return_value=mock_response)

        chunk = {
            "function_name": "add",
            "function_body_code": "def add(a, b):\n    return a + b",
            "parameters": ["a", "b"],
            "docstring": "Add two numbers",
        }
        context = "Simple arithmetic function, no external dependencies."

        result = agent.generate_test_for_chunk(chunk, context, "python")

        assert isinstance(result, str)
        assert "def test_" in result or "test" in result.lower()
        agent.chain.invoke.assert_called_once()

    @patch("src.autoqa.generation.agent.ChatOpenAI")
    def test_generate_test_javascript(self, mock_openai):
        """Test test generation for JavaScript code."""
        mock_openai_instance = MagicMock()
        mock_openai.return_value = mock_openai_instance

        mock_response = MagicMock()
        mock_response.content = "describe('add', () => {\n  test('adds two numbers', () => {\n    expect(add(1, 1)).toBe(2);\n  });\n});"
        mock_openai_instance.__or__.return_value.invoke.return_value = mock_response

        agent = TestGenerationAgent()
        agent.chain.invoke = MagicMock(return_value=mock_response)

        chunk = {
            "function_name": "add",
            "function_body_code": "function add(a, b) {\n  return a + b;\n}",
            "parameters": ["a", "b"],
            "docstring": "Add two numbers",
        }
        context = "Simple function."

        result = agent.generate_test_for_chunk(chunk, context, "javascript")

        assert isinstance(result, str)
        assert "describe" in result or "test" in result
        agent.chain.invoke.assert_called_once()

    @patch("src.autoqa.generation.agent.ChatOpenAI")
    def test_generate_test_with_external_dependencies(self, mock_openai):
        """Test generation with external dependency context."""
        mock_openai_instance = MagicMock()
        mock_openai.return_value = mock_openai_instance

        mock_response = MagicMock()
        mock_response.content = "import pytest\nfrom unittest.mock import patch\n\n@patch('module.external_call')\ndef test_process(mock_call):\n    pass"
        mock_openai_instance.__or__.return_value.invoke.return_value = mock_response

        agent = TestGenerationAgent()
        agent.chain.invoke = MagicMock(return_value=mock_response)

        chunk = {
            "function_name": "process",
            "function_body_code": "def process(data):\n    return external_call(data)",
            "parameters": ["data"],
            "docstring": "Process data with external call",
        }
        context = "Uses external API call: external_call(). Should be mocked in tests."

        result = agent.generate_test_for_chunk(chunk, context, "python")

        assert isinstance(result, str)
        # Verify that context was passed to the chain
        call_args = agent.chain.invoke.call_args
        assert "related_context" in call_args[0][0]
        assert "external_call" in call_args[0][0]["related_context"]

    @patch("src.autoqa.generation.agent.ChatOpenAI")
    def test_generate_test_invalid_chunk_missing_keys(self, mock_openai):
        """Test that ValueError is raised for invalid chunk."""
        mock_openai_instance = MagicMock()
        mock_openai.return_value = mock_openai_instance

        agent = TestGenerationAgent()

        # Missing function_body_code
        chunk = {
            "function_name": "test",
            "parameters": [],
        }

        with pytest.raises(ValueError) as exc_info:
            agent.generate_test_for_chunk(chunk, "context", "python")

        assert "required keys" in str(exc_info.value).lower()

    @patch("src.autoqa.generation.agent.ChatOpenAI")
    def test_generate_test_invalid_language(self, mock_openai):
        """Test that ValueError is raised for unsupported language."""
        mock_openai_instance = MagicMock()
        mock_openai.return_value = mock_openai_instance

        agent = TestGenerationAgent()

        chunk = {
            "function_name": "test",
            "function_body_code": "def test(): pass",
            "parameters": [],
        }

        with pytest.raises(ValueError) as exc_info:
            agent.generate_test_for_chunk(chunk, "context", "ruby")

        assert "Unsupported language" in str(exc_info.value)

    @patch("src.autoqa.generation.agent.ChatOpenAI")
    def test_generate_test_empty_code(self, mock_openai):
        """Test that ValueError is raised for empty function code."""
        mock_openai_instance = MagicMock()
        mock_openai.return_value = mock_openai_instance

        agent = TestGenerationAgent()

        chunk = {
            "function_name": "test",
            "function_body_code": "   ",  # Only whitespace
            "parameters": [],
        }

        with pytest.raises(ValueError) as exc_info:
            agent.generate_test_for_chunk(chunk, "context", "python")

        assert "cannot be empty" in str(exc_info.value).lower()

    @patch("src.autoqa.generation.agent.ChatOpenAI")
    def test_generate_test_not_dict_chunk(self, mock_openai):
        """Test that ValueError is raised when chunk is not a dictionary."""
        mock_openai_instance = MagicMock()
        mock_openai.return_value = mock_openai_instance

        agent = TestGenerationAgent()

        with pytest.raises(ValueError) as exc_info:
            agent.generate_test_for_chunk("not a dict", "context", "python")

        assert "must be a dictionary" in str(exc_info.value).lower()


class TestGenerateTestsBatch:
    """Tests for batch test generation."""

    @patch("src.autoqa.generation.agent.ChatOpenAI")
    def test_generate_tests_batch(self, mock_openai):
        """Test batch generation of tests."""
        mock_openai_instance = MagicMock()
        mock_openai.return_value = mock_openai_instance

        mock_response = MagicMock()
        mock_response.content = "import pytest\n\ndef test_func():\n    pass"
        mock_openai_instance.__or__.return_value.invoke.return_value = mock_response

        agent = TestGenerationAgent()
        agent.chain.invoke = MagicMock(return_value=mock_response)

        chunks = [
            {
                "function_name": "func1",
                "function_body_code": "def func1(): pass",
                "parameters": [],
            },
            {
                "function_name": "func2",
                "function_body_code": "def func2(): pass",
                "parameters": [],
            },
        ]
        contexts = ["Context 1", "Context 2"]

        results = agent.generate_tests_batch(chunks, contexts, "python")

        assert len(results) == 2
        assert results[0][0] == "func1"
        assert results[1][0] == "func2"

    @patch("src.autoqa.generation.agent.ChatOpenAI")
    def test_generate_tests_batch_length_mismatch(self, mock_openai):
        """Test that ValueError is raised for mismatched lengths."""
        mock_openai_instance = MagicMock()
        mock_openai.return_value = mock_openai_instance

        agent = TestGenerationAgent()

        chunks = [{"function_body_code": "def f(): pass"}]
        contexts = ["Context 1", "Context 2"]

        with pytest.raises(ValueError) as exc_info:
            agent.generate_tests_batch(chunks, contexts, "python")

        assert "must have the same length" in str(exc_info.value)


class TestValidateGeneratedTests:
    """Tests for test validation."""

    @patch("src.autoqa.generation.agent.ChatOpenAI")
    def test_validate_python_tests_valid(self, mock_openai):
        """Test validation of valid Python tests."""
        mock_openai_instance = MagicMock()
        mock_openai.return_value = mock_openai_instance

        agent = TestGenerationAgent()

        valid_code = "import pytest\n\ndef test_example():\n    assert True"
        result = agent.validate_generated_tests(valid_code, "python")

        assert result is True

    @patch("src.autoqa.generation.agent.ChatOpenAI")
    def test_validate_python_tests_invalid(self, mock_openai):
        """Test validation of invalid Python tests."""
        mock_openai_instance = MagicMock()
        mock_openai.return_value = mock_openai_instance

        agent = TestGenerationAgent()

        invalid_code = "def test(:\n    pass"  # Syntax error
        result = agent.validate_generated_tests(invalid_code, "python")

        assert result is False

    @patch("src.autoqa.generation.agent.ChatOpenAI")
    def test_validate_javascript_tests(self, mock_openai):
        """Test validation of JavaScript tests."""
        mock_openai_instance = MagicMock()
        mock_openai.return_value = mock_openai_instance

        agent = TestGenerationAgent()

        valid_code = "describe('test', () => {\n  test('example', () => {\n    expect(true).toBe(true);\n  });\n});"
        result = agent.validate_generated_tests(valid_code, "javascript")

        assert result is True


class TestTestGenerationChain:
    """Tests for TestGenerationChain wrapper class."""

    @patch("src.autoqa.generation.agent.ChatOpenAI")
    def test_chain_initialization(self, mock_openai):
        """Test chain initialization."""
        mock_openai_instance = MagicMock()
        mock_openai.return_value = mock_openai_instance

        chain = TestGenerationChain()

        assert chain.agent is not None
        assert isinstance(chain.agent, TestGenerationAgent)

    @patch("src.autoqa.generation.agent.ChatOpenAI")
    def test_process_code_element(self, mock_openai):
        """Test processing a single code element."""
        mock_openai_instance = MagicMock()
        mock_openai.return_value = mock_openai_instance

        mock_response = MagicMock()
        mock_response.content = "import pytest\n\ndef test_add():\n    assert add(1, 1) == 2"
        mock_openai_instance.__or__.return_value.invoke.return_value = mock_response

        chain = TestGenerationChain()
        chain.agent.chain.invoke = MagicMock(return_value=mock_response)

        result = chain.process_code_element(
            function_code="def add(a, b):\n    return a + b",
            function_name="add",
            parameters=["a", "b"],
            docstring="Add two numbers",
            rag_context="Simple arithmetic operation",
            language="python",
        )

        assert result["function_name"] == "add"
        assert isinstance(result["test_code"], str)
        assert isinstance(result["is_valid"], bool)
        assert result["language"] == "python"


class TestPromptTemplate:
    """Tests for the prompt template content."""

    @patch("src.autoqa.generation.agent.ChatOpenAI")
    def test_prompt_includes_test_framework_instructions(self, mock_openai):
        """Test that prompt includes framework-specific instructions."""
        mock_openai_instance = MagicMock()
        mock_openai.return_value = mock_openai_instance

        agent = TestGenerationAgent()

        template = agent.prompt_template.template

        # Check for key instructions
        assert "pytest" in template.lower()
        assert "jest" in template.lower()
        assert "mock" in template.lower()
        assert "edge case" in template.lower()
        assert "error handling" in template.lower()
        assert "happy path" in template.lower()

    @patch("src.autoqa.generation.agent.ChatOpenAI")
    def test_prompt_instructs_no_markdown(self, mock_openai):
        """Test that prompt instructs to return only code."""
        mock_openai_instance = MagicMock()
        mock_openai.return_value = mock_openai_instance

        agent = TestGenerationAgent()

        template = agent.prompt_template.template

        # Check for instruction about markdown
        assert "NO MARKDOWN" in template or "no markdown" in template.lower()
        assert "code" in template.lower()
