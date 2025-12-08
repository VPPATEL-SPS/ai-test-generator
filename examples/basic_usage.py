"""Example usage of AutoQA components."""

from pathlib import Path

from autoqa.generation.agent import TestGenerationAgent
from autoqa.parsing.parser import CodeParser

# Example 1: Parse code and extract functions
print("=" * 80)
print("Example 1: Code Parsing")
print("=" * 80)

parser = CodeParser()
parser.initialize_languages()

sample_code = """
def calculate_total(items):
    '''Calculate the total price of items.
    
    Args:
        items: List of item dictionaries with 'price' keys
        
    Returns:
        Total price as float
    '''
    return sum(item['price'] for item in items)

def validate_email(email):
    '''Check if email address is valid.'''
    import re
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email))
"""

functions = parser.extract_functions(sample_code, "python")
print(f"Found {len(functions)} functions:")
for func in functions:
    print(f"  - {func['function_name']}")
    print(f"    Parameters: {func['parameters']}")
    print(f"    Lines: {func['start_line']}-{func['end_line']}")
    print()

# Example 2: Generate tests with LLM
print("=" * 80)
print("Example 2: LLM-Powered Test Generation")
print("=" * 80)

try:
    agent = TestGenerationAgent(model="gpt-4")
    
    # Generate test for the first function
    if functions:
        print(f"Generating test for: {functions[0]['function_name']}")
        test_code = agent.generate_test_for_chunk(
            chunk=functions[0],
            context="This is a utility function for calculating totals",
            language="python"
        )
        print("Generated test:")
        print("-" * 80)
        print(test_code)
        print("-" * 80)
except Exception as e:
    print(f"Error: {e}")
    print("Make sure OPENAI_API_KEY is set in your environment")

# Example 3: Batch test generation
print()
print("=" * 80)
print("Example 3: Batch Test Generation")
print("=" * 80)

try:
    agent = TestGenerationAgent(model="gpt-4")
    tests = agent.generate_tests_batch(
        chunks=functions,
        context="These are utility functions",
        language="python"
    )
    print(f"Generated {len(tests)} test files")
    for i, test in enumerate(tests):
        if test:
            print(f"Test {i+1}: {len(test)} characters")
except Exception as e:
    print(f"Error: {e}")
