# Auto Test Generator - Visual Workflow

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                                                             │
│                    USER INTERFACE                           │
│                                                             │
│   CLI Arguments  ←→  Config File  ←→  Environment Vars      │
│                                                             │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│                                                             │
│                   ORCHESTRATOR                              │
│              (Main Workflow Controller)                     │
│                                                             │
└──┬────────┬─────────┬──────────┬─────────┬────────┬────────┘
   │        │         │          │         │        │
   │        │         │          │         │        │
   ▼        ▼         ▼          ▼         ▼        ▼
┌────┐  ┌──────┐  ┌──────┐  ┌────────┐ ┌──────┐ ┌──────┐
│Lang│  │File  │  │Agent │  │Valid   │ │Cover │ │Git   │
│Det │  │Mgr   │  │(LG)  │  │ator    │ │age   │ │Mgr   │
└────┘  └──────┘  └──────┘  └────────┘ └──────┘ └──────┘
                     │
                     ▼
            ┌─────────────────┐
            │  AWS Bedrock    │
            │  Claude Models  │
            └─────────────────┘
```

## Detailed Workflow Steps

```
╔═══════════════════════════════════════════════════════════╗
║  STEP 1: INITIALIZATION                                   ║
╚═══════════════════════════════════════════════════════════╝

    User Input
       ↓
    Parse CLI Args
       ↓
    Load Config
       ↓
    Validate Settings
       ↓
    Initialize Components


╔═══════════════════════════════════════════════════════════╗
║  STEP 2: LANGUAGE DETECTION                               ║
╚═══════════════════════════════════════════════════════════╝

    Scan Repository
       ↓
    Count File Extensions
       ↓
    Identify Primary Language ──────────→ Python
       ↓                                    │
    Check for Framework Indicators          │
       ↓                                    │
    Detect Framework ───────────────────→ Flask/Django/Lambda
       ↓                                    │
    Recommend Test Framework ────────────→ pytest
       ↓
    Detect Package Manager ──────────────→ pip/poetry/pipenv


╔═══════════════════════════════════════════════════════════╗
║  STEP 3: FILE DISCOVERY                                   ║
╚═══════════════════════════════════════════════════════════╝

    Walk Directory Tree
       ↓
    Filter by Extension
       ↓
    Apply .testignore Patterns
       │
       ├─ Exclude: tests/, node_modules/, venv/
       ├─ Exclude: *.md, *.yaml, requirements.txt
       └─ Include: *.py, *.js, *.java, etc.
       ↓
    Return Source Files List
       ↓
    [file1.py, file2.py, file3.py]


╔═══════════════════════════════════════════════════════════╗
║  STEP 4: TEST GENERATION (LangGraph Workflow)             ║
╚═══════════════════════════════════════════════════════════╝

    ┌─────────────────────────────────────┐
    │  State: TestGenerationState         │
    │  - messages: []                     │
    │  - source_files: [...]              │
    │  - language_info: {...}             │
    │  - test_files: {}                   │
    │  - errors: []                       │
    └───────────────┬─────────────────────┘
                    │
                    ▼
    ┌─────────────────────────────────────┐
    │  NODE: analyze_code                 │
    │                                     │
    │  - Analyze source code structure    │
    │  - Identify functions/classes       │
    │  - Determine dependencies           │
    │  - Plan test strategy               │
    └───────────────┬─────────────────────┘
                    │
                    ▼
                AWS Bedrock
                    │
                    │ Analysis Result
                    ▼
    ┌─────────────────────────────────────┐
    │  NODE: generate_tests               │
    │                                     │
    │  For each source file:              │
    │    - Read source code               │
    │    - Create generation prompt       │
    │    - Call AWS Bedrock               │
    │    - Extract test code              │
    │    - Store in test_files map        │
    └───────────────┬─────────────────────┘
                    │
                    ▼
    ┌─────────────────────────────────────┐
    │  Prompt to Bedrock:                 │
    │                                     │
    │  "Generate comprehensive tests for: │
    │   - Language: Python                │
    │   - Framework: Flask                │
    │   - Test Framework: pytest          │
    │   - Source Code: [...]              │
    │   - Include: mocks, edge cases,     │
    │     error handling, assertions"     │
    └───────────────┬─────────────────────┘
                    │
                    ▼
                AWS Bedrock
                (Claude Model)
                    │
                    │ Generated Test Code
                    ▼
    ┌─────────────────────────────────────┐
    │  Extract & Parse Response           │
    │  - Remove markdown formatting       │
    │  - Extract code blocks              │
    │  - Clean up test code               │
    └───────────────┬─────────────────────┘
                    │
                    ▼
    ┌─────────────────────────────────────┐
    │  NODE: finalize                     │
    │  - Mark workflow complete           │
    │  - Return test files map            │
    └───────────────┬─────────────────────┘
                    │
                    ▼
                Final State


╔═══════════════════════════════════════════════════════════╗
║  STEP 5: FILE WRITING                                     ║
╚═══════════════════════════════════════════════════════════╝

    For each (source_file, test_code):
       │
       ├─ Calculate test file path
       │    source: server/app.py
       │    test: tests/server/test_app.py
       │
       ├─ Create directories
       │    mkdir -p tests/server/
       │
       └─ Write test file
            ✓ tests/server/test_app.py


╔═══════════════════════════════════════════════════════════╗
║  STEP 6: VALIDATION                                       ║
╚═══════════════════════════════════════════════════════════╝

    Run Test Command
       │
       ├─ Python: pytest tests/ -v --json-report
       ├─ JavaScript: jest --json
       └─ Java: mvn test
       │
       ▼
    Collect Results
       │
       ├─ Total tests: 15
       ├─ Passed: 14
       ├─ Failed: 1
       └─ Errors: []
       │
       ▼
    Generate Report
       │
       └─ validation_results.json


╔═══════════════════════════════════════════════════════════╗
║  STEP 7: COVERAGE ANALYSIS                                ║
╚═══════════════════════════════════════════════════════════╝

    Run Coverage Command
       │
       ├─ Python: pytest --cov=server/ --cov-report=json
       ├─ JavaScript: jest --coverage
       └─ Java: mvn jacoco:report
       │
       ▼
    Parse Coverage Data
       │
       ├─ Total Coverage: 87.5%
       ├─ server/app.py: 92%
       ├─ server/utils.py: 78%
       └─ Uncovered Lines: [45, 67, 89]
       │
       ▼
    Generate Reports
       │
       ├─ coverage.json
       ├─ htmlcov/index.html
       └─ Markdown summary


╔═══════════════════════════════════════════════════════════╗
║  STEP 8: GIT & PR CREATION                                ║
╚═══════════════════════════════════════════════════════════╝

    Create Branch
       │
       git checkout -b auto-test-generation
       │
       ▼
    Stage Files
       │
       git add tests/ coverage.json htmlcov/
       │
       ▼
    Commit Changes
       │
       git commit -m "Add auto-generated tests"
       │
       ▼
    Push Branch
       │
       git push origin auto-test-generation
       │
       ▼
    Create PR
       │
       ├─ Title: "Auto-generated unit tests..."
       ├─ Body: Coverage summary + file list
       └─ Base: main
       │
       ▼
    Return PR URL
       │
       https://github.com/user/repo/pull/123


╔═══════════════════════════════════════════════════════════╗
║  FINAL OUTPUT                                             ║
╚═══════════════════════════════════════════════════════════╝

    Results Dictionary:
    {
      "success": true,
      "language_info": {
        "language": "python",
        "framework": "aws-lambda",
        "test_framework": "pytest"
      },
      "source_files": ["server/app.py", ...],
      "test_files": {
        "server/app.py": "import pytest\n...",
        ...
      },
      "validation": {
        "success": true,
        "total_tests": 15,
        "passed": 14,
        "failed": 1
      },
      "coverage": {
        "success": true,
        "total_coverage": 87.5,
        "file_coverage": {...}
      },
      "pr_info": {
        "success": true,
        "pr_url": "https://github.com/..."
      },
      "errors": []
    }
```

## Component Interaction Matrix

```
                 Lang  File  Agent  Valid  Cover  Git   PR
                 Det   Mgr   (LG)   ator   age    Mgr   Cr
              ┌─────┬─────┬─────┬─────┬─────┬─────┬─────┐
Orchestrator  │  ✓  │  ✓  │  ✓  │  ✓  │  ✓  │  ✓  │  ✓  │
              ├─────┼─────┼─────┼─────┼─────┼─────┼─────┤
Lang Detector │  -  │  ✓  │  ✓  │     │     │     │     │
              ├─────┼─────┼─────┼─────┼─────┼─────┼─────┤
File Manager  │     │  -  │  ✓  │  ✓  │  ✓  │  ✓  │     │
              ├─────┼─────┼─────┼─────┼─────┼─────┼─────┤
Agent (LG)    │     │     │  -  │     │     │     │     │
              ├─────┼─────┼─────┼─────┼─────┼─────┼─────┤
Validator     │     │     │     │  -  │  ✓  │     │     │
              ├─────┼─────┼─────┼─────┼─────┼─────┼─────┤
Coverage      │     │     │     │     │  -  │     │     │
              ├─────┼─────┼─────┼─────┼─────┼─────┼─────┤
Git Manager   │     │     │     │     │     │  -  │  ✓  │
              ├─────┼─────┼─────┼─────┼─────┼─────┼─────┤
PR Creator    │     │     │     │     │     │     │  -  │
              └─────┴─────┴─────┴─────┴─────┴─────┴─────┘

Legend: ✓ = Direct interaction, - = Self
```

## Data Flow

```
┌──────────────┐
│ Source Files │
└──────┬───────┘
       │
       ▼
┌──────────────────┐      ┌─────────────┐
│ Language Info    │◀─────│ Detector    │
└──────┬───────────┘      └─────────────┘
       │
       ▼
┌──────────────────┐      ┌─────────────┐
│ Filtered Files   │◀─────│ File Mgr    │
└──────┬───────────┘      └─────────────┘
       │
       ▼
┌──────────────────┐      ┌─────────────┐      ┌──────────┐
│ Generation       │◀─────│ Agent (LG)  │◀─────│ Bedrock  │
│ Prompts          │      └─────────────┘      └──────────┘
└──────┬───────────┘
       │
       ▼
┌──────────────────┐
│ Generated Tests  │
└──────┬───────────┘
       │
       ├─────────────┐
       │             │
       ▼             ▼
┌──────────┐   ┌──────────┐
│ Validator│   │ Coverage │
└─────┬────┘   └─────┬────┘
      │              │
      └──────┬───────┘
             │
             ▼
      ┌──────────────┐
      │   Results    │
      └──────┬───────┘
             │
             ▼
      ┌──────────────┐      ┌─────────┐
      │  Git Manager │─────▶│ GitHub  │
      └──────────────┘      └─────────┘
```

## Error Handling Flow

```
            Any Step
                │
                ▼
        ┌───────────────┐
        │ Error Occurs? │
        └───┬───────┬───┘
            │       │
           Yes     No
            │       │
            ▼       ▼
    ┌──────────┐  Continue
    │ Capture  │     │
    │ Error    │     │
    └────┬─────┘     │
         │           │
         ▼           │
    ┌──────────┐    │
    │ Add to   │    │
    │ errors[] │    │
    └────┬─────┘    │
         │           │
         ▼           │
    ┌──────────┐    │
    │ Log      │    │
    │ Details  │    │
    └────┬─────┘    │
         │           │
         ▼           │
    ┌──────────┐    │
    │ Continue │    │
    │ or Fail? │    │
    └────┬─────┘    │
         │           │
         ├──────────┘
         │
         ▼
    ┌──────────┐
    │ Return   │
    │ Results  │
    │ with     │
    │ errors[] │
    └──────────┘
```

---

This workflow ensures:
- ✅ Robust error handling
- ✅ Clear data flow
- ✅ Modular components
- ✅ Comprehensive validation
- ✅ Full automation capability
