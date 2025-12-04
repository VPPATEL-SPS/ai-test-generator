"""Main test generator orchestrator."""
import asyncio
from pathlib import Path
from typing import Dict, Any, List, Optional

from .config import TestGeneratorConfig
from .language_detector import LanguageDetector
from .file_manager import FileManager
from .agent import TestGeneratorAgent
from .validator import TestValidator, CoverageReporter
from .git_manager import GitManager, PRCreator


class TestGeneratorOrchestrator:
    """Orchestrates the complete test generation workflow."""
    
    def __init__(self, config: TestGeneratorConfig):
        """Initialize orchestrator with configuration."""
        self.config = config
        self.language_detector = LanguageDetector(config.repo_path)
        self.file_manager = FileManager(config.repo_path, config.ignore_file)
        self.agent = TestGeneratorAgent(config)
        self.validator = TestValidator(config.repo_path)
        self.coverage_reporter = CoverageReporter(config.repo_path)
        
        if config.create_pr:
            try:
                self.git_manager = GitManager(config.repo_path)
                self.pr_creator = PRCreator(config.github_token)
            except ValueError as e:
                print(f"Warning: {e}")
                self.git_manager = None
                self.pr_creator = None
    
    async def run(self) -> Dict[str, Any]:
        """
        Run the complete test generation workflow.
        
        Returns:
            Results dictionary with test generation outcome
        """
        print("🚀 Starting Auto Test Generator\n")
        
        results = {
            "success": False,
            "language_info": {},
            "source_files": [],
            "test_files": {},
            "validation": {},
            "coverage": {},
            "pr_info": {},
            "errors": []
        }
        
        try:
            # Step 1: Detect language and framework
            print("📋 Step 1: Detecting language and framework...")
            language_info = self.language_detector.detect(self.config.target_path)
            results["language_info"] = {
                "language": language_info.language,
                "framework": language_info.framework,
                "test_framework": language_info.test_framework,
                "package_manager": language_info.package_manager,
            }
            
            print(f"   Language: {language_info.language}")
            print(f"   Framework: {language_info.framework or 'None'}")
            print(f"   Test Framework: {language_info.test_framework}\n")
            
            if language_info.language == 'unknown':
                results["errors"].append("Could not detect programming language")
                return results
            
            # Step 2: Get source files
            print("📁 Step 2: Scanning for source files...")
            source_files = self.file_manager.get_source_files(
                self.config.target_path,
                language_info.language
            )
            results["source_files"] = source_files
            
            print(f"   Found {len(source_files)} source files to test\n")
            
            if not source_files:
                results["errors"].append("No source files found")
                return results
            
            # Limit files if configured
            if self.config.max_tests_per_file and len(source_files) > self.config.max_tests_per_file:
                print(f"   Limiting to first {self.config.max_tests_per_file} files")
                source_files = source_files[:self.config.max_tests_per_file]
            
            # Step 3: Generate tests
            print("🤖 Step 3: Generating tests with AWS Bedrock...")
            generation_result = await self.agent.generate(source_files, language_info)
            
            test_files_map = generation_result.get("test_files", {})
            results["test_files"] = test_files_map
            
            if generation_result.get("errors"):
                results["errors"].extend(generation_result["errors"])
            
            print(f"   Generated {len(test_files_map)} test files\n")
            
            if not test_files_map:
                results["errors"].append("No tests were generated")
                return results
            
            # Step 4: Write test files
            print("💾 Step 4: Writing test files...")
            written_files = []
            test_pattern = self.language_detector.get_test_file_pattern(
                language_info.language,
                language_info.test_framework
            )
            test_dir = self.language_detector.get_test_directory(language_info.language)
            
            for source_file, test_code in test_files_map.items():
                test_path = self.file_manager.create_test_file_path(
                    source_file,
                    test_dir,
                    test_pattern
                )
                
                self.file_manager.write_test_file(test_path, test_code)
                written_files.append(str(test_path))
                print(f"   ✓ {self.file_manager.get_relative_path(str(test_path))}")
            
            print()
            
            # Step 4.5: Check for missing dependencies in generated tests
            print("🔍 Step 4.5: Checking test dependencies...")
            missing_deps = self._check_test_dependencies(test_files_map, language_info)
            if missing_deps:
                print(f"   ⚠️  Warning: Generated tests may require these packages:")
                for dep in missing_deps:
                    print(f"      - {dep}")
                print(f"   💡 Consider installing: pip install {' '.join(missing_deps)}")
            else:
                print(f"   ✓ No missing dependencies detected")
            print()
            
            # Step 5: Validate tests
            print("✅ Step 5: Validating generated tests...")
            validation_results = self.validator.validate_python_tests(
                written_files,
                source_files
            )
            results["validation"] = validation_results
            
            if validation_results["success"]:
                print(f"   ✓ All tests passed ({validation_results['passed']}/{validation_results['total_tests']})\n")
            else:
                print(f"   ⚠️  Some tests failed or had errors")
                for error in validation_results.get("errors", []):
                    print(f"      {error}")
                print()
            
            # Step 6: Generate coverage report
            print("📊 Step 6: Generating coverage report...")
            coverage_data = self.coverage_reporter.generate_coverage(
                written_files,
                source_files
            )
            results["coverage"] = coverage_data
            
            if coverage_data["success"]:
                print(f"   ✓ Coverage: {coverage_data['total_coverage']:.2f}%")
                
                if coverage_data['total_coverage'] >= self.config.coverage_threshold:
                    print(f"   ✓ Meets coverage threshold ({self.config.coverage_threshold}%)\n")
                else:
                    print(f"   ⚠️  Below coverage threshold ({self.config.coverage_threshold}%)\n")
            else:
                print(f"   ⚠️  Coverage generation had issues")
                for error in coverage_data.get("errors", []):
                    print(f"      {error}")
                print()
            
            # Step 7: Create PR
            if self.config.create_pr and self.git_manager and self.pr_creator:
                print("🔀 Step 7: Creating Pull Request...")
                
                # Create branch
                if self.git_manager.create_branch(self.config.branch_name):
                    # Add files
                    files_to_add = written_files.copy()
                    
                    # Add coverage report if exists
                    if coverage_data.get("report_path"):
                        coverage_files = [
                            "coverage.json",
                            "htmlcov/"
                        ]
                        files_to_add.extend(coverage_files)
                    
                    if self.git_manager.add_files(files_to_add):
                        # Create commit message
                        commit_msg = f"Add auto-generated tests ({len(written_files)} files)"
                        
                        if self.git_manager.commit_changes(commit_msg):
                            # Push branch
                            if self.git_manager.push_branch(self.config.branch_name):
                                # Create PR
                                repo_info = self.git_manager.get_repo_info()
                                
                                # Generate PR body
                                pr_body = self._generate_pr_body(
                                    source_files,
                                    written_files,
                                    validation_results,
                                    coverage_data
                                )
                                
                                pr_result = self.pr_creator.create_pr(
                                    owner=repo_info["owner"],
                                    repo=repo_info["repo"],
                                    title=self.config.pr_title,
                                    body=pr_body,
                                    head_branch=self.config.branch_name
                                )
                                
                                results["pr_info"] = pr_result
                                
                                if pr_result["success"]:
                                    print(f"   ✓ {pr_result['message']}\n")
                                else:
                                    print(f"   ⚠️  PR creation failed: {pr_result['error']}\n")
            else:
                print("⏭️  Step 7: Skipping PR creation (disabled)\n")
            
            results["success"] = True
            print("✨ Test generation completed successfully!")
            
        except Exception as e:
            results["errors"].append(f"Unexpected error: {str(e)}")
            print(f"\n❌ Error: {str(e)}")
        
        return results
    
    def _generate_pr_body(
        self,
        source_files: List[str],
        test_files: List[str],
        validation: Dict[str, Any],
        coverage: Dict[str, Any]
    ) -> str:
        """Generate PR description body."""
        
        body = f"{self.config.pr_body}\n\n"
        body += "## Summary\n\n"
        body += f"This PR adds {len(test_files)} auto-generated test files covering {len(source_files)} source files.\n\n"
        
        # Test validation summary
        body += "## Test Results\n\n"
        if validation["success"]:
            body += f"✅ All {validation['total_tests']} tests passed\n\n"
        else:
            body += f"⚠️ {validation['failed']}/{validation['total_tests']} tests failed\n\n"
        
        # Coverage summary
        if coverage["success"]:
            body += self.coverage_reporter.generate_coverage_summary(coverage)
        else:
            body += "## Coverage Report\n\n"
            body += "❌ Coverage report generation failed\n\n"
        
        # Generated files
        body += "\n## Generated Test Files\n\n"
        for test_file in test_files:
            rel_path = self.file_manager.get_relative_path(test_file)
            body += f"- `{rel_path}`\n"
        
        body += "\n---\n\n"
        body += "*Generated using Auto Test Generator with AWS Bedrock and LangChain*\n"
        
        return body
    
    def _check_test_dependencies(self, test_files_map: Dict[str, str], language_info) -> List[str]:
        """Check for missing dependencies in generated tests."""
        if language_info.language != 'python':
            return []
        
        # Common test dependencies that might be missing
        import_patterns = {
            'pytest-flask': ['from flask', 'import flask'],
            'pytest-django': ['from django', 'import django'],
            'pytest-asyncio': ['import asyncio', '@pytest.mark.asyncio'],
            'requests-mock': ['import requests_mock'],
            'responses': ['import responses'],
            'freezegun': ['from freezegun', 'import freezegun'],
            'faker': ['from faker', 'import faker'],
        }
        
        missing = set()
        all_test_code = '\n'.join(test_files_map.values())
        
        for package, patterns in import_patterns.items():
            if any(pattern in all_test_code for pattern in patterns):
                # Check if package might be installed (basic check)
                try:
                    __import__(package.replace('-', '_'))
                except ImportError:
                    missing.add(package)
        
        return sorted(missing)
