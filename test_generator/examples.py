"""Example usage of the auto test generator."""
import asyncio
import os
from pathlib import Path

from test_generator import (
    TestGeneratorConfig,
    TestGeneratorOrchestrator,
    LanguageDetector
)


async def example_basic():
    """Basic example: Generate tests for current repository."""
    print("=" * 60)
    print("Example 1: Basic Test Generation")
    print("=" * 60)
    
    config = TestGeneratorConfig(
        repo_path=".",
        create_pr=False,  # Don't create PR for example
    )
    
    orchestrator = TestGeneratorOrchestrator(config)
    results = await orchestrator.run()
    
    if results["success"]:
        print(f"\n✅ Successfully generated {len(results['test_files'])} test files")
    else:
        print(f"\n❌ Generation failed: {results['errors']}")
    
    return results


async def example_specific_folder():
    """Generate tests for specific folder."""
    print("\n" + "=" * 60)
    print("Example 2: Generate Tests for Specific Folder")
    print("=" * 60)
    
    config = TestGeneratorConfig(
        repo_path=".",
        target_path="server/",  # Only server folder
        test_output_dir="tests",
        coverage_threshold=85.0,
        create_pr=False,
    )
    
    orchestrator = TestGeneratorOrchestrator(config)
    results = await orchestrator.run()
    
    if results["success"]:
        print(f"\n✅ Generated tests with {results['coverage']['total_coverage']:.2f}% coverage")
    
    return results


async def example_with_pr():
    """Generate tests and create PR."""
    print("\n" + "=" * 60)
    print("Example 3: Generate Tests with PR Creation")
    print("=" * 60)
    
    # Check for GitHub token
    if not os.getenv("GITHUB_TOKEN"):
        print("⚠️  GITHUB_TOKEN not set. Skipping PR creation.")
        return None
    
    config = TestGeneratorConfig(
        repo_path=".",
        target_path="server/",
        branch_name="auto-tests-example",
        pr_title="[Example] Auto-generated unit tests",
        pr_body="This is an example PR created by the auto test generator.",
        create_pr=True,
    )
    
    orchestrator = TestGeneratorOrchestrator(config)
    results = await orchestrator.run()
    
    if results["success"] and results.get("pr_info", {}).get("success"):
        print(f"\n✅ PR created: {results['pr_info']['pr_url']}")
    
    return results


async def example_language_detection():
    """Demonstrate language detection."""
    print("\n" + "=" * 60)
    print("Example 4: Language Detection")
    print("=" * 60)
    
    detector = LanguageDetector(".")
    
    # Detect for entire repo
    info = detector.detect()
    print(f"\nRepository Language Info:")
    print(f"  Language: {info.language}")
    print(f"  Framework: {info.framework}")
    print(f"  Test Framework: {info.test_framework}")
    print(f"  Package Manager: {info.package_manager}")
    print(f"  Version: {info.version}")
    print(f"  Confidence: {info.confidence:.2f}")
    
    # Detect for specific folder
    if Path("server").exists():
        server_info = detector.detect("server")
        print(f"\nServer Folder Language Info:")
        print(f"  Language: {server_info.language}")
        print(f"  Framework: {server_info.framework}")
        print(f"  Test Framework: {server_info.test_framework}")
    
    # Get test file patterns
    test_pattern = detector.get_test_file_pattern(info.language)
    test_dir = detector.get_test_directory(info.language)
    print(f"\nTest Configuration:")
    print(f"  Test File Pattern: {test_pattern}")
    print(f"  Test Directory: {test_dir}")


async def example_custom_model():
    """Use custom Bedrock model."""
    print("\n" + "=" * 60)
    print("Example 5: Custom Bedrock Model")
    print("=" * 60)
    
    config = TestGeneratorConfig(
        repo_path=".",
        target_path="server/",
        bedrock_model_id="us.anthropic.claude-sonnet-4-20250514-v1:0",  # Different model
        temperature=0.2,  # Lower temperature for more deterministic output
        max_tests_per_file=3,  # Limit to 3 files for demo
        create_pr=False,
    )
    
    orchestrator = TestGeneratorOrchestrator(config)
    results = await orchestrator.run()
    
    if results["success"]:
        print(f"\n✅ Generated tests using custom model")
        print(f"   Model: {config.bedrock_model_id}")
        print(f"   Temperature: {config.temperature}")
    
    return results


async def example_file_discovery():
    """Demonstrate file discovery with ignore patterns."""
    print("\n" + "=" * 60)
    print("Example 6: File Discovery with Ignore Patterns")
    print("=" * 60)
    
    from test_generator.file_manager import FileManager
    
    file_manager = FileManager(".", ".testignore")
    
    # Get Python source files
    python_files = file_manager.get_source_files(language="python")
    print(f"\nFound {len(python_files)} Python files:")
    for file in python_files[:5]:  # Show first 5
        rel_path = file_manager.get_relative_path(file)
        print(f"  - {rel_path}")
    
    if len(python_files) > 5:
        print(f"  ... and {len(python_files) - 5} more")
    
    # Show test file paths that would be created
    if python_files:
        print(f"\nExample test file locations:")
        for source_file in python_files[:3]:
            test_path = file_manager.create_test_file_path(
                source_file,
                "tests",
                "test_{filename}.py"
            )
            print(f"  {file_manager.get_relative_path(source_file)}")
            print(f"    → {file_manager.get_relative_path(str(test_path))}")


async def run_all_examples():
    """Run all examples."""
    print("\n")
    print("╔" + "=" * 58 + "╗")
    print("║" + " " * 10 + "AUTO TEST GENERATOR EXAMPLES" + " " * 20 + "║")
    print("╚" + "=" * 58 + "╝")
    
    # Example 4: Language detection (no API calls)
    await example_language_detection()
    
    # Example 6: File discovery (no API calls)
    await example_file_discovery()
    
    # Uncomment to run examples that make API calls:
    # await example_basic()
    # await example_specific_folder()
    # await example_custom_model()
    # await example_with_pr()
    
    print("\n" + "=" * 60)
    print("Examples completed!")
    print("=" * 60)
    print("\nTo run full test generation examples:")
    print("  1. Ensure AWS credentials are configured")
    print("  2. Set GITHUB_TOKEN for PR creation")
    print("  3. Uncomment the API-calling examples above")


if __name__ == "__main__":
    asyncio.run(run_all_examples())
