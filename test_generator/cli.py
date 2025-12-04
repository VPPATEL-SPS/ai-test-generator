#!/usr/bin/env python
"""Command-line interface for Auto Test Generator."""
import argparse
import asyncio
import sys
from pathlib import Path

from .config import TestGeneratorConfig
from .orchestrator import TestGeneratorOrchestrator


def parse_args():
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Auto Unit Test Generator with AWS Bedrock and LangChain",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Generate tests for entire repository
  python -m test_generator.cli
  
  # Generate tests for specific folder
  python -m test_generator.cli --path server/
  
  # Skip PR creation
  python -m test_generator.cli --no-pr
  
  # Custom branch name
  python -m test_generator.cli --branch feature/add-tests
  
  # Use different Bedrock model
  python -m test_generator.cli --model us.anthropic.claude-sonnet-4-20250514-v1:0
        """
    )
    
    parser.add_argument(
        "--repo-path",
        type=str,
        default=".",
        help="Path to repository (default: current directory)"
    )
    
    parser.add_argument(
        "--path",
        type=str,
        default=None,
        help="Specific folder to generate tests for (relative to repo root)"
    )
    
    parser.add_argument(
        "--ignore-file",
        type=str,
        default=".testignore",
        help="Ignore patterns file (default: .testignore)"
    )
    
    parser.add_argument(
        "--test-dir",
        type=str,
        default="tests",
        help="Output directory for tests (default: tests)"
    )
    
    parser.add_argument(
        "--coverage-threshold",
        type=float,
        default=80.0,
        help="Minimum coverage percentage (default: 80.0)"
    )
    
    parser.add_argument(
        "--max-files",
        type=int,
        default=None,
        help="Maximum number of files to generate tests for"
    )
    
    parser.add_argument(
        "--no-pr",
        action="store_true",
        help="Skip PR creation"
    )
    
    parser.add_argument(
        "--branch",
        type=str,
        default="auto-test-generation",
        help="Branch name for PR (default: auto-test-generation)"
    )
    
    parser.add_argument(
        "--pr-title",
        type=str,
        default="Auto-generated unit tests with coverage report",
        help="PR title"
    )
    
    parser.add_argument(
        "--model",
        type=str,
        default="us.anthropic.claude-sonnet-4-20250514-v1:0",
        help="Bedrock model ID (default: Claude 4 Sonnet)"
    )
    
    parser.add_argument(
        "--region",
        type=str,
        default="us-east-1",
        help="AWS region for Bedrock (default: us-east-1)"
    )
    
    parser.add_argument(
        "--temperature",
        type=float,
        default=0.3,
        help="LLM temperature (default: 0.3)"
    )
    
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Verbose output"
    )
    
    return parser.parse_args()


async def main():
    """Main entry point."""
    args = parse_args()
    
    # Create configuration
    config = TestGeneratorConfig(
        bedrock_model_id=args.model,
        bedrock_region=args.region,
        repo_path=args.repo_path,
        target_path=args.path,
        ignore_file=args.ignore_file,
        test_output_dir=args.test_dir,
        coverage_threshold=args.coverage_threshold,
        max_tests_per_file=args.max_files,
        create_pr=not args.no_pr,
        branch_name=args.branch,
        pr_title=args.pr_title,
        temperature=args.temperature,
    )
    
    # Validate repo path
    repo_path = Path(config.repo_path)
    if not repo_path.exists():
        print(f"❌ Error: Repository path does not exist: {config.repo_path}")
        sys.exit(1)
    
    # Check for ignore file
    ignore_file = repo_path / config.ignore_file
    if not ignore_file.exists():
        print(f"⚠️  Warning: Ignore file not found: {config.ignore_file}")
        print("   Using default ignore patterns")
    
    # Run orchestrator
    orchestrator = TestGeneratorOrchestrator(config)
    results = await orchestrator.run()
    
    # Print summary
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)
    
    if results["success"]:
        print(f"✅ Status: SUCCESS")
        print(f"📝 Generated: {len(results['test_files'])} test files")
        
        if results.get("validation", {}).get("success"):
            validation = results["validation"]
            print(f"✅ Tests: {validation['passed']}/{validation['total_tests']} passed")
        
        if results.get("coverage", {}).get("success"):
            coverage = results["coverage"]
            print(f"📊 Coverage: {coverage['total_coverage']:.2f}%")
        
        if results.get("pr_info", {}).get("success"):
            print(f"🔀 PR: {results['pr_info']['pr_url']}")
    else:
        print(f"❌ Status: FAILED")
        if results.get("errors"):
            print("\nErrors:")
            for error in results["errors"]:
                print(f"  - {error}")
        sys.exit(1)
    
    print("="*60)


if __name__ == "__main__":
    asyncio.run(main())
