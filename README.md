# AutoQA

Production-grade automated test generator using AST parsing, RAG, and LLMs.

## Overview

AutoQA ingests GitHub repositories, parses code into Abstract Syntax Trees (AST), uses Retrieval-Augmented Generation (RAG) to understand dependencies, and generates unit tests using Large Language Models (LLMs).

## Architecture

### Core Components

- **Ingestion**: GitHub repository cloning and preparation
- **Parsing**: Tree-sitter based AST generation
- **RAG Engine**: Qdrant-powered dependency understanding
- **Generation**: LLM-powered test generation
- **Sandbox**: Docker-based secure test execution

## Tech Stack

- **Language**: Python 3.11+
- **AST Parsing**: Tree-sitter
- **Orchestration**: LangChain / LangGraph
- **Vector Storage**: Qdrant
- **LLM Providers**: 
  - OpenAI (GPT-4, GPT-3.5 Turbo)
  - AWS Bedrock (Claude 3.5 Sonnet, Claude 3, Titan)
- **Execution**: Docker
- **Version Control**: GitPython

## Project Structure

```
test-generator-ai/
├── src/
│   └── autoqa/
│       ├── __init__.py
│       ├── ingestion/          # GitHub repo ingestion
│       ├── parsing/            # AST parsing with tree-sitter
│       ├── rag_engine/         # RAG for dependency understanding
│       ├── generation/         # LLM-based test generation
│       └── sandbox/            # Docker-based test execution
├── tests/                      # Unit tests
├── config/                     # Configuration files
├── pyproject.toml             # Poetry configuration
└── README.md
```

## Installation

### Prerequisites

- Python 3.11+
- Poetry
- Docker
- **LLM Provider** (choose one):
  - OpenAI API key, OR
  - AWS Account with Bedrock access (supports SSO)

### Setup

```bash
# Install dependencies
poetry install

# Build tree-sitter grammars (required for code parsing)
poetry run python scripts/build_grammars.py

# Activate virtual environment (Poetry 2.0+)
source $(poetry env info --path)/bin/activate

# Or use poetry run for individual commands
poetry run python -m src.main --help

# Configure LLM Provider (choose one):

# Option 1: OpenAI
export OPENAI_API_KEY="your-api-key"

# Option 2: AWS Bedrock with SSO
aws configure sso  # Configure SSO profile
aws sso login --profile my-sso-profile
```

See [LLM Provider Configuration Guide](docs/LLM_PROVIDER_CONFIG.md) for detailed setup.

## Usage

### CLI Examples

**OpenAI (Default):**
```bash
# Use GPT-4
poetry run python -m src.main --repo_url https://github.com/user/repo

# Use GPT-3.5 Turbo (faster/cheaper)
poetry run python -m src.main --repo_url https://github.com/user/repo --model gpt-3.5-turbo
```

**AWS Bedrock with SSO:**
```bash
# Use Claude 3.5 Sonnet
poetry run python -m src.main \
  --repo_url https://github.com/user/repo \
  --provider bedrock \
  --aws-profile my-sso-profile

# Use specific model
poetry run python -m src.main \
  --repo_url https://github.com/user/repo \
  --provider bedrock \
  --model us.anthropic.claude-sonnet-4-20250514-v1:0 \
  --aws-profile my-sso-profile \
  --aws-region us-east-1
```

**Additional Options:**
```bash
# JavaScript tests
poetry run python -m src.main --repo_url https://github.com/user/repo --language javascript

# Custom output location
poetry run python -m src.main --repo_url https://github.com/user/repo --output_dir ./my_tests

# Verbose output + keep repo
poetry run python -m src.main --repo_url https://github.com/user/repo --verbose --keep_repo
```

### Python API Example

```python
from pathlib import Path
from src.autoqa.sandbox.runner import TestRunner

runner = TestRunner()
result = runner.run_test(
    test_code="import pytest\ndef test_example(): assert 1 + 1 == 2",
    language="python",
    repo_path=Path("/path/to/repo")
)

if result["success"]:
    print("Tests passed!")
else:
    print(f"Tests failed: {result['logs']}")
```

### Parser Example

```python
from src.autoqa.parsing.parser import CodeParser

parser = CodeParser()
parser.initialize_languages()

code = open("example.py").read()
functions = parser.extract_functions(code, "python")

for func in functions:
    print(f"Function: {func['function_name']}")
    print(f"Parameters: {func['parameters']}")
    print(f"Lines: {func['start_line']}-{func['end_line']}")
```

## Development

### Code Quality

```bash
# Format code
black src/ tests/

# Lint code
ruff check src/ tests/

# Type checking
mypy src/

# Run tests
pytest tests/ -v --cov=src/autoqa
```

### Pre-commit Hooks

```bash
pre-commit install
```

## License

MIT
