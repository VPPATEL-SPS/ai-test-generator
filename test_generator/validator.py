"""Test validation and coverage module."""
import subprocess
import json
import os
from pathlib import Path
from typing import Dict, Any, List, Optional


class TestValidator:
    """Validates generated tests by running them."""
    
    def __init__(self, repo_path: str):
        """Initialize validator."""
        self.repo_path = Path(repo_path)
    
    def validate_python_tests(
        self, 
        test_files: List[str],
        source_files: List[str]
    ) -> Dict[str, Any]:
        """
        Run Python tests and collect results.
        
        Args:
            test_files: List of test file paths
            source_files: List of source file paths
            
        Returns:
            Validation results including pass/fail and errors
        """
        results = {
            "success": False,
            "total_tests": 0,
            "passed": 0,
            "failed": 0,
            "errors": [],
            "output": ""
        }
        
        if not test_files:
            results["errors"].append("No test files to validate")
            return results
        
        try:
            # Run pytest (without json-report plugin which may not be installed)
            cmd = [
                "python", "-m", "pytest",
                "-v",
                "--tb=short"
            ] + test_files
            
            process = subprocess.run(
                cmd,
                cwd=str(self.repo_path),
                capture_output=True,
                text=True,
                timeout=300  # 5 minute timeout
            )
            
            results["output"] = process.stdout
            
            # Parse from stdout
            results["success"] = process.returncode == 0
            results["total_tests"] = self._count_tests_from_output(process.stdout)
            results["passed"] = results["total_tests"] if results["success"] else 0
            results["failed"] = 0 if results["success"] else results["total_tests"]
            
            if process.returncode != 0:
                results["errors"].append(f"Tests failed: {process.stderr}")
                
        except subprocess.TimeoutExpired:
            results["errors"].append("Test execution timed out")
        except Exception as e:
            results["errors"].append(f"Error running tests: {str(e)}")
        
        return results
    
    def _count_tests_from_output(self, output: str) -> int:
        """Count tests from pytest output."""
        count = 0
        for line in output.split('\n'):
            if '::test_' in line or 'PASSED' in line or 'FAILED' in line:
                count += 1
        return count


class CoverageReporter:
    """Generates code coverage reports."""
    
    def __init__(self, repo_path: str):
        """Initialize coverage reporter."""
        self.repo_path = Path(repo_path)
    
    def generate_coverage(
        self,
        test_files: List[str],
        source_files: List[str],
        output_format: str = "json"
    ) -> Dict[str, Any]:
        """
        Generate coverage report.
        
        Args:
            test_files: List of test file paths
            source_files: List of source file paths
            output_format: Output format (json, html, xml)
            
        Returns:
            Coverage report data
        """
        coverage_data = {
            "success": False,
            "total_coverage": 0.0,
            "file_coverage": {},
            "uncovered_lines": {},
            "report_path": None,
            "errors": []
        }
        
        if not test_files or not source_files:
            coverage_data["errors"].append("No tests or source files provided")
            return coverage_data
        
        try:
            # Create source file patterns for coverage
            source_patterns = []
            for source_file in source_files:
                rel_path = Path(source_file).relative_to(self.repo_path)
                source_patterns.append(str(rel_path))
            
            # Run pytest with coverage
            cmd = [
                "python", "-m", "pytest",
                "--cov=" + ",".join(set(str(Path(f).parent.relative_to(self.repo_path)) for f in source_files)),
                "--cov-report=json",
                "--cov-report=html",
                "--cov-report=term-missing",
                "-v"
            ] + test_files
            
            process = subprocess.run(
                cmd,
                cwd=str(self.repo_path),
                capture_output=True,
                text=True,
                timeout=300
            )
            
            # Parse JSON coverage report
            coverage_json = self.repo_path / "coverage.json"
            if coverage_json.exists():
                with open(coverage_json, 'r') as f:
                    coverage_report = json.load(f)
                
                coverage_data["success"] = True
                coverage_data["total_coverage"] = coverage_report.get("totals", {}).get("percent_covered", 0.0)
                
                # Extract per-file coverage
                for file_path, file_data in coverage_report.get("files", {}).items():
                    summary = file_data.get("summary", {})
                    coverage_data["file_coverage"][file_path] = {
                        "percent_covered": summary.get("percent_covered", 0.0),
                        "num_statements": summary.get("num_statements", 0),
                        "covered_lines": summary.get("covered_lines", 0),
                        "missing_lines": summary.get("missing_lines", 0)
                    }
                    
                    # Track uncovered lines
                    missing = file_data.get("missing_lines", [])
                    if missing:
                        coverage_data["uncovered_lines"][file_path] = missing
                
                # Set report path
                html_report = self.repo_path / "htmlcov" / "index.html"
                if html_report.exists():
                    coverage_data["report_path"] = str(html_report)
            else:
                coverage_data["errors"].append("Coverage report not generated")
            
            if process.returncode != 0:
                coverage_data["errors"].append(f"Coverage generation had warnings: {process.stderr}")
                
        except subprocess.TimeoutExpired:
            coverage_data["errors"].append("Coverage generation timed out")
        except Exception as e:
            coverage_data["errors"].append(f"Error generating coverage: {str(e)}")
        
        return coverage_data
    
    def generate_coverage_summary(self, coverage_data: Dict[str, Any]) -> str:
        """
        Generate a markdown summary of coverage results.
        
        Args:
            coverage_data: Coverage data from generate_coverage
            
        Returns:
            Markdown formatted summary
        """
        summary = "## Coverage Report\n\n"
        
        if not coverage_data["success"]:
            summary += "❌ Coverage generation failed\n\n"
            summary += "Errors:\n"
            for error in coverage_data["errors"]:
                summary += f"- {error}\n"
            return summary
        
        total_coverage = coverage_data["total_coverage"]
        
        # Add emoji based on coverage level
        if total_coverage >= 80:
            emoji = "✅"
        elif total_coverage >= 60:
            emoji = "⚠️"
        else:
            emoji = "❌"
        
        summary += f"{emoji} **Total Coverage: {total_coverage:.2f}%**\n\n"
        
        # File-level coverage
        summary += "### Coverage by File\n\n"
        summary += "| File | Coverage | Statements | Missing Lines |\n"
        summary += "|------|----------|------------|---------------|\n"
        
        for file_path, file_cov in sorted(coverage_data["file_coverage"].items()):
            percent = file_cov["percent_covered"]
            statements = file_cov["num_statements"]
            missing = file_cov["missing_lines"]
            
            emoji = "✅" if percent >= 80 else "⚠️" if percent >= 60 else "❌"
            summary += f"| {emoji} `{file_path}` | {percent:.1f}% | {statements} | {missing} |\n"
        
        # Uncovered lines details
        if coverage_data["uncovered_lines"]:
            summary += "\n### Uncovered Lines Detail\n\n"
            for file_path, lines in sorted(coverage_data["uncovered_lines"].items()):
                if lines:
                    summary += f"**{file_path}**: Lines {', '.join(map(str, lines[:10]))}"
                    if len(lines) > 10:
                        summary += f" (and {len(lines) - 10} more)"
                    summary += "\n\n"
        
        # Report location
        if coverage_data["report_path"]:
            summary += f"\n📊 Full HTML report: `{coverage_data['report_path']}`\n"
        
        return summary
