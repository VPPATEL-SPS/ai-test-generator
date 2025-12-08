"""LLM-powered test generation agent using LangChain."""

import os
from typing import Any, Optional

from langchain.prompts import PromptTemplate
from loguru import logger


class TestGenerationError(Exception):
    """Custom exception for test generation errors."""

    pass


class TestGenerationAgent:
    """LLM-powered agent for generating unit tests from code."""

    SUPPORTED_PROVIDERS = {"openai", "bedrock"}
    
    # Model mappings for each provider
    PROVIDER_MODELS = {
        "openai": ["gpt-4", "gpt-4-turbo", "gpt-3.5-turbo"],
        "bedrock": [
            "anthropic.claude-3-5-sonnet-20240620-v1:0",
        ],
    }

    def __init__(
        self,
        provider: str = "openai",
        model: Optional[str] = None,
        temperature: float = 0.3,
        api_key: Optional[str] = None,
        aws_profile: Optional[str] = None,
        aws_region: Optional[str] = None,
    ) -> None:
        """Initialize the test generation agent.

        Args:
            provider: LLM provider ('openai' or 'bedrock')
            model: Model name. If None, uses provider default.
                   - OpenAI: 'gpt-4', 'gpt-3.5-turbo'
                   - Bedrock: 'us.anthropic.claude-sonnet-4-20250514-v1:0'
            temperature: Sampling temperature (0.0-1.0). Lower = more deterministic.
            api_key: OpenAI API key (only for OpenAI provider). 
                    If None, uses OPENAI_API_KEY environment variable.
            aws_profile: AWS profile name for SSO (only for Bedrock).
                        If None, uses AWS_PROFILE or default credentials.
            aws_region: AWS region for Bedrock (default: us-east-1).

        Raises:
            TestGenerationError: If provider is unsupported or initialization fails.

        Examples:
            >>> # OpenAI with API key
            >>> agent = TestGenerationAgent(provider="openai", model="gpt-4")
            
            >>> # AWS Bedrock with SSO
            >>> agent = TestGenerationAgent(
            ...     provider="bedrock",
            ...     model="anthropic.claude-3-5-sonnet-20240620-v1:0",
            ...     aws_profile="my-sso-profile",
            ...     aws_region="us-west-2"
            ... )
        """
        provider = provider.lower()
        if provider not in self.SUPPORTED_PROVIDERS:
            raise TestGenerationError(
                f"Unsupported provider: {provider}. "
                f"Supported: {', '.join(self.SUPPORTED_PROVIDERS)}"
            )

        self.provider = provider
        self.temperature = temperature
        self.aws_profile = aws_profile
        self.aws_region = aws_region or os.getenv("AWS_REGION", "us-east-1")

        # Set default model based on provider
        if model is None:
            self.model = "gpt-4" if provider == "openai" else "anthropic.claude-3-5-sonnet-20240620-v1:0"
        else:
            self.model = model

        # Initialize the appropriate LLM client
        if provider == "openai":
            self.llm = self._init_openai(api_key)
        else:  # bedrock
            self.llm = self._init_bedrock()

        self.prompt_template = self._create_prompt_template()
        self.chain = self.prompt_template | self.llm

    def _init_openai(self, api_key: Optional[str]) -> Any:
        """Initialize OpenAI LLM.

        Args:
            api_key: OpenAI API key

        Returns:
            ChatOpenAI instance

        Raises:
            TestGenerationError: If initialization fails
        """
        try:
            from langchain_openai import ChatOpenAI

            llm = ChatOpenAI(
                model=self.model,
                temperature=self.temperature,
                api_key=api_key,
            )
            logger.info(f"Initialized OpenAI with model: {self.model}")
            return llm
        except ImportError as e:
            raise TestGenerationError(
                "langchain-openai is not installed. Install with: pip install langchain-openai"
            ) from e
        except Exception as e:
            raise TestGenerationError(
                f"Failed to initialize OpenAI client. "
                f"Ensure OPENAI_API_KEY is set in environment: {e}"
            ) from e

    def _init_bedrock(self) -> Any:
        """Initialize AWS Bedrock LLM with SSO support.

        Returns:
            ChatBedrock instance

        Raises:
            TestGenerationError: If initialization fails
        """
        try:
            import boto3
            from langchain_aws import ChatBedrock

            # Create boto3 session with optional profile
            session_kwargs = {"region_name": self.aws_region}
            if self.aws_profile:
                session_kwargs["profile_name"] = self.aws_profile
                logger.info(f"Using AWS profile: {self.aws_profile}")

            session = boto3.Session(**session_kwargs)
            # Create Bedrock client
            bedrock_client = session.client("bedrock-runtime")

            # Initialize ChatBedrock
            llm = ChatBedrock(
                model_id=self.model,
                client=bedrock_client,
                model_kwargs={
                    "temperature": self.temperature,
                    "max_tokens": 4096,
                },
            )
            logger.info(f"Initialized AWS Bedrock with model: {self.model} in region: {self.aws_region}")
            return llm
        except ImportError as e:
            raise TestGenerationError(
                "Required packages not installed. Install with: pip install langchain-aws boto3"
            ) from e
        except Exception as e:
            raise TestGenerationError(
                f"Failed to initialize Bedrock client. "
                f"Ensure AWS credentials are configured (SSO login or environment variables): {e}"
            ) from e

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
