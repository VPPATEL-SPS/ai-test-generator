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
- **LLM Integration**: OpenAI (LangChain-OpenAI)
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
- OpenAI API key

### Setup

```bash
# Install dependencies
poetry install

# Activate virtual environment
poetry shell

# Set environment variables
export OPENAI_API_KEY="your-api-key"
```

## Usage

### CLI Example

Generate tests for any GitHub repository:

```bash
# Basic: Python from GitHub
python -m src.main --repo_url https://github.com/user/repo

# JavaScript tests
python -m src.main --repo_url https://github.com/user/repo --language javascript

# Custom output location
python -m src.main --repo_url https://github.com/user/repo --output_dir ./my_tests

# Verbose output + keep repo
python -m src.main --repo_url https://github.com/user/repo --verbose --keep_repo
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
