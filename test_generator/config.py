"""Configuration for the auto test generator."""
import os
from typing import Optional
from dataclasses import dataclass, field


@dataclass
class TestGeneratorConfig:
    """Configuration for test generation."""
    
    # AWS Bedrock settings
    bedrock_model_id: str = field(
        default_factory=lambda: os.getenv("BEDROCK_MODEL_ID", "us.anthropic.claude-sonnet-4-20250514-v1:0")
    )
    bedrock_region: str = field(
        default_factory=lambda: os.getenv("AWS_REGION", "us-east-1")
    )
    
    # Repository settings
    repo_path: str = "."
    target_path: Optional[str] = None  # Specific folder to generate tests for
    ignore_file: str = ".testignore"
    
    # Test generation settings
    test_output_dir: str = "tests"
    coverage_threshold: float = 80.0  # Minimum coverage percentage
    max_tests_per_file: int = 10
    
    # Git settings
    create_pr: bool = True
    branch_name: str = field(
        default_factory=lambda: "auto-test-generation"
    )
    pr_title: str = "Auto-generated unit tests with coverage report"
    pr_body: str = "This PR contains automatically generated unit tests with coverage analysis."
    
    # GitHub settings (for PR creation)
    github_token: Optional[str] = field(
        default_factory=lambda: os.getenv("GITHUB_TOKEN")
    )
    
    # LLM settings
    temperature: float = 0.3
    max_tokens: int = 4000
    
    def __post_init__(self):
        """Validate configuration."""
        if self.create_pr and not self.github_token:
            print("Warning: GITHUB_TOKEN not set. PR creation will be disabled.")
            self.create_pr = False
