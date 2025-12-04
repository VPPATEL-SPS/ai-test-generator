"""LangGraph workflow for test generation using AWS Bedrock."""
import json
import os
from typing import TypedDict, Annotated, List, Dict, Any
from pathlib import Path

from langchain_aws import ChatBedrock
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages

from .config import TestGeneratorConfig
from .language_detector import LanguageInfo


class TestGenerationState(TypedDict):
    """State for the test generation workflow."""
    messages: Annotated[list, add_messages]
    source_files: List[str]
    language_info: Dict[str, Any]
    current_file: str
    test_code: str
    test_files: Dict[str, str]  # filename -> test code
    validation_results: Dict[str, Any]
    coverage_report: Dict[str, Any]
    errors: List[str]
    stage: str


class TestGeneratorAgent:
    """LangGraph-based test generator using AWS Bedrock."""
    
    def __init__(self, config: TestGeneratorConfig):
        """Initialize the test generator agent."""
        self.config = config
        self.llm = self._create_llm()
        self.workflow = self._build_workflow()
        
    def _create_llm(self) -> ChatBedrock:
        """Create AWS Bedrock LLM."""
        return ChatBedrock(
            model_id=self.config.bedrock_model_id,
            region_name=self.config.bedrock_region,
            model_kwargs={
                "temperature": self.config.temperature,
                "max_tokens": self.config.max_tokens,
            }
        )
    
    def _build_workflow(self) -> StateGraph:
        """Build the LangGraph workflow."""
        workflow = StateGraph(TestGenerationState)
        
        # Add nodes
        workflow.add_node("analyze_code", self.analyze_code_node)
        workflow.add_node("generate_tests", self.generate_tests_node)
        workflow.add_node("finalize", self.finalize_node)
        
        # Add edges
        workflow.set_entry_point("analyze_code")
        workflow.add_edge("analyze_code", "generate_tests")
        workflow.add_edge("generate_tests", "finalize")
        workflow.add_edge("finalize", END)
        
        return workflow.compile()
    
    async def analyze_code_node(self, state: TestGenerationState) -> TestGenerationState:
        """Analyze source code to understand structure and dependencies."""
        messages = state.get("messages", [])
        source_files = state.get("source_files", [])
        language_info = state.get("language_info", {})
        
        analysis_prompt = f"""You are a senior software engineer analyzing code for test generation.

Language: {language_info.get('language')}
Framework: {language_info.get('framework')}
Test Framework: {language_info.get('test_framework')}

Files to analyze: {len(source_files)}

For each file, identify:
1. Functions/methods to test
2. Classes and their methods
3. Input/output types
4. Edge cases to consider
5. Dependencies and mocks needed
6. Complexity level (simple, moderate, complex)

Provide a structured analysis that will guide test generation.
"""
        
        messages.append({"role": "user", "content": analysis_prompt})
        response = await self.llm.ainvoke(messages)
        messages.append({"role": "assistant", "content": response.content})
        
        return {
            **state,
            "messages": messages,
            "stage": "analyzed"
        }
    
    async def generate_tests_node(self, state: TestGenerationState) -> TestGenerationState:
        """Generate test code for each source file."""
        messages = state.get("messages", [])
        source_files = state.get("source_files", [])
        language_info = state.get("language_info", {})
        test_files = state.get("test_files", {})
        
        for source_file in source_files:
            try:
                # Read source file
                with open(source_file, 'r', encoding='utf-8') as f:
                    source_code = f.read()
                
                # Generate test
                test_code = await self._generate_test_for_file(
                    source_file, 
                    source_code, 
                    language_info,
                    messages
                )
                
                # Store test code
                test_files[source_file] = test_code
                
            except Exception as e:
                errors = state.get("errors", [])
                errors.append(f"Error generating test for {source_file}: {str(e)}")
                state["errors"] = errors
        
        return {
            **state,
            "test_files": test_files,
            "stage": "generated"
        }
    
    async def _generate_test_for_file(
        self, 
        source_file: str, 
        source_code: str,
        language_info: Dict[str, Any],
        messages: List[Dict[str, str]]
    ) -> str:
        """Generate test code for a single file."""
        
        # Create test generation prompt
        test_prompt = self._create_test_prompt(
            source_file,
            source_code,
            language_info
        )
        
        # Generate test using LLM
        test_messages = messages.copy()
        test_messages.append({"role": "user", "content": test_prompt})
        
        response = await self.llm.ainvoke(test_messages)
        
        # Extract test code from response
        test_code = self._extract_code_from_response(response.content)
        
        # Validate the generated test code
        test_code = self._validate_and_fix_test_code(test_code, language_info.get('language', 'python'))
        
        return test_code
    
    def _create_test_prompt(
        self, 
        source_file: str,
        source_code: str,
        language_info: Dict[str, Any]
    ) -> str:
        """Create a prompt for test generation."""
        
        language = language_info.get('language', 'python')
        framework = language_info.get('framework', 'none')
        test_framework = language_info.get('test_framework', 'pytest')
        
        prompt = f"""Generate comprehensive unit tests for the following {language} code.

File: {source_file}
Framework: {framework}
Test Framework: {test_framework}

Source Code:
```{language}
{source_code}
```

Requirements:
1. Write complete, runnable tests using {test_framework}
2. Test all public functions/methods
3. Include edge cases and error handling
4. Mock external dependencies (API calls, database, file I/O)
5. Use appropriate assertions
6. Follow {test_framework} best practices
7. Include docstrings explaining what each test does
8. Aim for high code coverage (>80%)
9. Keep tests focused and independent
10. CRITICAL: Every test function MUST have a complete body with assertions
11. Never leave function bodies empty or incomplete
12. All test functions must be fully implemented and executable

Generate ONLY the test code in a single code block, no explanations before or after.
Start with imports and include all necessary test functions with complete implementations.
"""
        
        if language == 'python':
            prompt += """
Example structure:
```python
import pytest
from unittest.mock import Mock, patch
from source_module import function_to_test

def test_function_success():
    \"\"\"Test successful execution.\"\"\"
    result = function_to_test(valid_input)
    assert result == expected_output

def test_function_error_handling():
    \"\"\"Test error handling.\"\"\"
    with pytest.raises(ValueError):
        function_to_test(invalid_input)
```
"""
        
        return prompt
    
    def _extract_code_from_response(self, response_content: str) -> str:
        """Extract code from LLM response."""
        # Try to extract code from markdown code blocks
        if "```" in response_content:
            # Find all code blocks
            code_blocks = []
            in_code_block = False
            current_block = []
            
            for line in response_content.split('\n'):
                stripped = line.strip()
                if stripped.startswith('```'):
                    if in_code_block:
                        # End of code block
                        if current_block:  # Only add non-empty blocks
                            code_blocks.append('\n'.join(current_block))
                        current_block = []
                        in_code_block = False
                    else:
                        # Start of code block - skip the line with language identifier
                        in_code_block = True
                        # Don't include the ```python or ``` line
                        continue
                else:
                    if in_code_block:
                        current_block.append(line)
            
            # If still in code block at end, add what we have
            if in_code_block and current_block:
                code_blocks.append('\n'.join(current_block))
            
            # Return the largest code block (likely the main test code)
            if code_blocks:
                return max(code_blocks, key=len).strip()
        
        # If no code blocks found, return the entire response
        return response_content.strip()
    
    def _validate_and_fix_test_code(self, test_code: str, language: str) -> str:
        """Validate and fix common issues in generated test code."""
        if language != 'python':
            return test_code
        
        lines = test_code.split('\n')
        fixed_lines = []
        i = 0
        
        while i < len(lines):
            line = lines[i]
            fixed_lines.append(line)
            
            # Check for function definition without body
            if line.strip().startswith('def ') and line.strip().endswith(':'):
                # Look ahead to see if next non-empty line is indented
                j = i + 1
                has_body = False
                while j < len(lines):
                    next_line = lines[j]
                    if next_line.strip():  # Non-empty line
                        if next_line.startswith(' ') or next_line.startswith('\t'):
                            has_body = True
                        break
                    j += 1
                
                # If no body found, add a pass statement
                if not has_body:
                    indent = '    '  # Default 4-space indent
                    if '    ' in line:
                        indent = ' ' * (len(line) - len(line.lstrip()) + 4)
                    fixed_lines.append(f'{indent}pass  # TODO: Implement test')
            
            i += 1
        
        return '\n'.join(fixed_lines)
    
    async def finalize_node(self, state: TestGenerationState) -> TestGenerationState:
        """Finalize the workflow."""
        return {
            **state,
            "stage": "completed"
        }
    
    async def generate(
        self, 
        source_files: List[str],
        language_info: LanguageInfo
    ) -> Dict[str, Any]:
        """
        Generate tests for the given source files.
        
        Args:
            source_files: List of source file paths
            language_info: Language detection information
            
        Returns:
            Dictionary with test files and metadata
        """
        initial_state: TestGenerationState = {
            "messages": [],
            "source_files": source_files,
            "language_info": {
                "language": language_info.language,
                "framework": language_info.framework,
                "test_framework": language_info.test_framework,
                "package_manager": language_info.package_manager,
                "version": language_info.version,
            },
            "current_file": "",
            "test_code": "",
            "test_files": {},
            "validation_results": {},
            "coverage_report": {},
            "errors": [],
            "stage": "initialized"
        }
        
        # Run workflow
        final_state = await self.workflow.ainvoke(initial_state)
        
        return {
            "test_files": final_state.get("test_files", {}),
            "errors": final_state.get("errors", []),
            "stage": final_state.get("stage", "unknown")
        }
