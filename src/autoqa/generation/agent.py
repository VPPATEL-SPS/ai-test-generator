"""LLM-powered test generation agent using LangChain."""

from typing import Any, Optional

from langchain.prompts import PromptTemplate
from langchain_openai import ChatOpenAI
from loguru import logger


class TestGenerationError(Exception):
    """Custom exception for test generation errors."""

    pass


class TestGenerationAgent:
    """LLM-powered agent for generating unit tests from code."""

    def __init__(
        self,
        model: str = "gpt-4",
        temperature: float = 0.3,
        api_key: Optional[str] = None,
    ) -> None:
        """Initialize the test generation agent.

        Args:
            model: OpenAI model name (e.g., 'gpt-4', 'gpt-3.5-turbo')
            temperature: Sampling temperature (0.0-1.0). Lower = more deterministic.
            api_key: OpenAI API key. If None, uses OPENAI_API_KEY environment variable.

        Raises:
            TestGenerationError: If API key is not provided or found in environment.
        """
        self.model = model
        self.temperature = temperature

        try:
            self.llm = ChatOpenAI(
                model=model,
                temperature=temperature,
                api_key=api_key,
            )
            logger.info(f"Initialized ChatOpenAI with model: {model}")
        except Exception as e:
            raise TestGenerationError(
                f"Failed to initialize OpenAI client. "
                f"Ensure OPENAI_API_KEY is set in environment: {e}"
            ) from e

        self.prompt_template = self._create_prompt_template()
        self.chain = self.prompt_template | self.llm

    @staticmethod
    def _create_prompt_template() -> PromptTemplate:
        """Create the prompt template for test generation.

        Returns:
            PromptTemplate configured for test generation.
        """
        template = """You are a Senior QA Engineer expert in writing comprehensive unit tests.

Your task is to generate unit tests for the following code:

**Language**: {language}
**Function Name**: {function_name}
**Function Code**:
```
{function_code}
```

**Context**: {context}

Generate comprehensive unit tests that:
1. Use the appropriate testing framework:
   - Python: Use pytest with fixtures, parametrize, and mocking
   - JavaScript: Use Jest with describe/test blocks and mocking
2. Cover happy path, edge cases, and error handling
3. Mock external dependencies (APIs, databases, file system, etc.)
4. Include docstrings/comments explaining what each test validates
5. Follow testing best practices and naming conventions
6. Ensure tests are isolated and don't depend on each other

**IMPORTANT**: 
- Return ONLY the test code without markdown code blocks or explanations
- Do NOT include the original function code in your response
- Start directly with import statements (Python) or test code (JavaScript)

Generate the tests now:"""

        return PromptTemplate(
            input_variables=["language", "function_name", "function_code", "context"],
            template=template,
        )

    def generate_test_for_chunk(
        self,
        chunk: dict[str, Any],
        context: str = "",
        language: str = "python",
    ) -> str:
        """Generate test code for a single code chunk (function/method).

        Args:
            chunk: Dictionary containing:
                - function_name (str): Name of the function
                - function_body_code (str): Complete function source code
                - parameters (list, optional): Function parameters
                - docstring (str, optional): Function documentation
            context: Additional context about the code (from RAG engine)
            language: Programming language ('python' or 'javascript')

        Returns:
            Generated test code as a string.

        Raises:
            TestGenerationError: If generation fails or chunk is invalid.

        Example:
            >>> agent = TestGenerationAgent()
            >>> chunk = {
            ...     "function_name": "calculate_total",
            ...     "function_body_code": "def calculate_total(items):\\n    return sum(item['price'] for item in items)",
            ...     "parameters": ["items"],
            ... }
            >>> test_code = agent.generate_test_for_chunk(chunk, language="python")
        """
        # Validate chunk
        if not isinstance(chunk, dict):
            raise TestGenerationError(f"chunk must be a dictionary, got {type(chunk)}")

        function_name = chunk.get("function_name", "unknown")
        function_code = chunk.get("function_body_code", "")

        if not function_code:
            raise TestGenerationError(
                f"Missing 'function_body_code' in chunk for function: {function_name}"
            )

        # Validate language
        language = language.lower()
        if language not in {"python", "javascript"}:
            raise TestGenerationError(
                f"Unsupported language: {language}. Supported: python, javascript"
            )

        try:
            logger.debug(f"Generating tests for function: {function_name}")

            # Invoke the LLM chain
            response = self.chain.invoke({
                "language": language,
                "function_name": function_name,
                "function_code": function_code,
                "context": context or "No additional context provided.",
            })

            # Extract text from response
            if hasattr(response, "content"):
                test_code = response.content
            else:
                test_code = str(response)

            # Clean up any markdown code blocks that might have leaked through
            test_code = self._clean_markdown(test_code)

            logger.debug(f"Generated {len(test_code)} characters of test code")
            return test_code

        except Exception as e:
            logger.error(f"Failed to generate test for {function_name}: {e}")
            raise TestGenerationError(
                f"Test generation failed for {function_name}: {e}"
            ) from e

    def generate_tests_batch(
        self,
        chunks: list[dict[str, Any]],
        context: str = "",
        language: str = "python",
    ) -> list[str]:
        """Generate tests for multiple code chunks.

        Args:
            chunks: List of chunk dictionaries
            context: Additional context (from RAG engine)
            language: Programming language

        Returns:
            List of generated test code strings (one per chunk)

        Example:
            >>> chunks = [chunk1, chunk2, chunk3]
            >>> tests = agent.generate_tests_batch(chunks, language="python")
        """
        results = []
        for i, chunk in enumerate(chunks):
            try:
                logger.info(f"Generating test {i+1}/{len(chunks)}")
                test_code = self.generate_test_for_chunk(chunk, context, language)
                results.append(test_code)
            except TestGenerationError as e:
                logger.warning(f"Skipping chunk {i+1}: {e}")
                results.append("")  # Empty string for failed generations
        return results

    @staticmethod
    def _clean_markdown(text: str) -> str:
        """Remove markdown code blocks from generated text.

        Args:
            text: Generated text possibly containing markdown

        Returns:
            Cleaned text without markdown code blocks
        """
        # Remove ```python or ```javascript code blocks
        text = text.strip()
        
        if text.startswith("```"):
            # Find the end of the first line (language identifier)
            first_newline = text.find("\n")
            if first_newline > 0:
                text = text[first_newline + 1:]
            
            # Remove trailing ```
            if text.endswith("```"):
                text = text[:-3]
        
        return text.strip()

    def validate_generated_tests(self, test_code: str, language: str = "python") -> bool:
        """Validate that generated test code is syntactically correct.

        Args:
            test_code: Generated test code
            language: Programming language

        Returns:
            True if valid, False otherwise
        """
        if not test_code or not test_code.strip():
            return False

        if language == "python":
            try:
                compile(test_code, "<generated>", "exec")
                return True
            except SyntaxError as e:
                logger.warning(f"Generated Python test has syntax error: {e}")
                return False
        elif language == "javascript":
            # Basic validation: check for common test keywords
            required_keywords = ["describe", "test", "expect"]
            has_keywords = any(keyword in test_code for keyword in required_keywords)
            return has_keywords
        
        return True


class TestGenerationChain:
    """Wrapper for test generation with additional validation and processing."""

    def __init__(self, agent: TestGenerationAgent):
        """Initialize the chain.

        Args:
            agent: TestGenerationAgent instance
        """
        self.agent = agent

    def process_code_element(
        self,
        chunk: dict[str, Any],
        context: str = "",
        language: str = "python",
        validate: bool = True,
    ) -> tuple[str, bool]:
        """Process a code element and generate tests with validation.

        Args:
            chunk: Code chunk dictionary
            context: Additional context
            language: Programming language
            validate: Whether to validate generated tests

        Returns:
            Tuple of (test_code, is_valid)
        """
        test_code = self.agent.generate_test_for_chunk(chunk, context, language)

        if validate:
            is_valid = self.agent.validate_generated_tests(test_code, language)
            if not is_valid:
                logger.warning(
                    f"Generated test for {chunk.get('function_name')} "
                    "failed validation"
                )
            return test_code, is_valid

        return test_code, True
