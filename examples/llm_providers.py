"""Example: Using different LLM providers with AutoQA."""

from autoqa.generation.agent import TestGenerationAgent

# Sample code to generate tests for
sample_chunk = {
    "function_name": "calculate_discount",
    "function_body_code": """def calculate_discount(price, discount_percent):
    '''Calculate discounted price.
    
    Args:
        price: Original price
        discount_percent: Discount percentage (0-100)
        
    Returns:
        Discounted price
    '''
    if discount_percent < 0 or discount_percent > 100:
        raise ValueError("Discount must be between 0 and 100")
    return price * (1 - discount_percent / 100)""",
    "parameters": ["price", "discount_percent"],
}

print("=" * 80)
print("Example 1: Using OpenAI GPT-4")
print("=" * 80)

try:
    # Initialize with OpenAI (requires OPENAI_API_KEY environment variable)
    agent_openai = TestGenerationAgent(
        provider="openai",
        model="gpt-4",
        temperature=0.3
    )
    
    test_code = agent_openai.generate_test_for_chunk(
        chunk=sample_chunk,
        context="This is a utility function for calculating discounts",
        language="python"
    )
    
    print("Generated test code:")
    print("-" * 80)
    print(test_code)
    print("-" * 80)
    
except Exception as e:
    print(f"Error: {e}")
    print("\nMake sure to set OPENAI_API_KEY environment variable:")
    print("  export OPENAI_API_KEY='sk-your-key-here'")

print("\n")
print("=" * 80)
print("Example 2: Using AWS Bedrock with SSO")
print("=" * 80)

try:
    # Initialize with AWS Bedrock (requires AWS SSO login)
    agent_bedrock = TestGenerationAgent(
        provider="bedrock",
        model="us.anthropic.claude-sonnet-4-20250514-v1:0",
        aws_profile="my-sso-profile",  # Replace with your SSO profile name
        aws_region="us-east-1",
        temperature=0.3
    )
    
    test_code = agent_bedrock.generate_test_for_chunk(
        chunk=sample_chunk,
        context="This is a utility function for calculating discounts",
        language="python"
    )
    
    print("Generated test code:")
    print("-" * 80)
    print(test_code)
    print("-" * 80)
    
except Exception as e:
    print(f"Error: {e}")
    print("\nMake sure to:")
    print("  1. Configure AWS SSO: aws configure sso")
    print("  2. Login: aws sso login --profile my-sso-profile")
    print("  3. Update the aws_profile parameter in this script")

print("\n")
print("=" * 80)
print("Example 3: Using different models")
print("=" * 80)

models_examples = {
    "OpenAI": {
        "provider": "openai",
        "models": ["gpt-4", "gpt-3.5-turbo"],
    },
    "Bedrock": {
        "provider": "bedrock",
        "models": [
            "us.anthropic.claude-sonnet-4-20250514-v1:0",
        ],
    },
}

for provider_name, config in models_examples.items():
    print(f"\n{provider_name} Models:")
    for model in config["models"]:
        print(f"  - {model}")

print("\n")
print("=" * 80)
print("Cost Comparison (approximate per test)")
print("=" * 80)
print("OpenAI GPT-4:           $0.02 - $0.05")
print("OpenAI GPT-3.5 Turbo:   $0.001 - $0.003")
print("Bedrock Claude 3.5:     $0.01 - $0.03")
print("Bedrock Claude Haiku:   $0.001 - $0.002")
