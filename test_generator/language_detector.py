"""Language and framework detection module."""
import os
import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass


@dataclass
class LanguageInfo:
    """Information about detected language and framework."""
    language: str
    framework: Optional[str] = None
    test_framework: Optional[str] = None
    package_manager: Optional[str] = None
    version: Optional[str] = None
    confidence: float = 1.0


class LanguageDetector:
    """Detects programming language and framework from repository structure."""
    
    # Language indicators by file extensions
    LANGUAGE_EXTENSIONS = {
        'python': ['.py'],
        'javascript': ['.js', '.jsx'],
        'typescript': ['.ts', '.tsx'],
        'java': ['.java'],
        'go': ['.go'],
        'ruby': ['.rb'],
        'php': ['.php'],
        'csharp': ['.cs'],
        'rust': ['.rs'],
        'kotlin': ['.kt'],
        'swift': ['.swift'],
    }
    
    # Framework detection patterns
    FRAMEWORK_INDICATORS = {
        'python': {
            'django': ['manage.py', 'django', 'settings.py'],
            'flask': ['flask', 'app.py', 'application.py'],
            'fastapi': ['fastapi', 'main.py'],
            'aws-lambda': ['lambda_function.py', 'handler.py', 'template.yaml', 'serverless.yml'],
            'pytest': ['pytest', 'conftest.py'],
        },
        'javascript': {
            'react': ['react', 'jsx', 'package.json'],
            'vue': ['vue', 'package.json'],
            'express': ['express', 'package.json'],
            'nextjs': ['next.config.js', 'pages/'],
            'node': ['package.json'],
        },
        'typescript': {
            'angular': ['angular.json', '@angular'],
            'react': ['tsconfig.json', 'jsx', 'tsx'],
            'nestjs': ['nest-cli.json', '@nestjs'],
        },
        'java': {
            'spring': ['pom.xml', 'spring', 'SpringApplication'],
            'maven': ['pom.xml'],
            'gradle': ['build.gradle'],
        },
        'go': {
            'gin': ['go.mod', 'gin-gonic'],
            'echo': ['go.mod', 'labstack/echo'],
        },
    }
    
    # Test framework recommendations
    TEST_FRAMEWORKS = {
        'python': {
            'default': 'pytest',
            'django': 'pytest-django',
            'flask': 'pytest-flask',
            'fastapi': 'pytest',
            'aws-lambda': 'pytest',
        },
        'javascript': {
            'default': 'jest',
            'react': 'jest',
            'vue': 'jest',
            'express': 'jest',
        },
        'typescript': {
            'default': 'jest',
            'angular': 'jasmine',
            'react': 'jest',
        },
        'java': {
            'default': 'junit',
            'spring': 'junit',
        },
        'go': {
            'default': 'testing',
        },
    }
    
    def __init__(self, repo_path: str):
        """Initialize detector with repository path."""
        self.repo_path = Path(repo_path)
        
    def detect(self, target_path: Optional[str] = None) -> LanguageInfo:
        """
        Detect language and framework.
        
        Args:
            target_path: Specific path to analyze (relative to repo_path)
            
        Returns:
            LanguageInfo with detected information
        """
        search_path = self.repo_path / target_path if target_path else self.repo_path
        
        # Count files by extension
        extension_counts = self._count_extensions(search_path)
        
        # Determine primary language
        language = self._determine_language(extension_counts)
        
        if not language:
            return LanguageInfo(
                language='unknown',
                confidence=0.0
            )
        
        # Detect framework
        framework = self._detect_framework(search_path, language)
        
        # Determine test framework
        test_framework = self._determine_test_framework(language, framework)
        
        # Detect package manager
        package_manager = self._detect_package_manager(search_path, language)
        
        # Detect version
        version = self._detect_version(search_path, language)
        
        return LanguageInfo(
            language=language,
            framework=framework,
            test_framework=test_framework,
            package_manager=package_manager,
            version=version,
            confidence=0.9 if framework else 0.7
        )
    
    def _count_extensions(self, path: Path) -> Dict[str, int]:
        """Count files by extension."""
        counts = {}
        
        for root, _, files in os.walk(path):
            # Skip common non-source directories
            if any(skip in root for skip in ['.git', 'node_modules', 'venv', '__pycache__', 'dist', 'build']):
                continue
                
            for file in files:
                ext = Path(file).suffix.lower()
                if ext:
                    counts[ext] = counts.get(ext, 0) + 1
                    
        return counts
    
    def _determine_language(self, extension_counts: Dict[str, int]) -> Optional[str]:
        """Determine primary language from extension counts."""
        language_scores = {}
        
        for lang, extensions in self.LANGUAGE_EXTENSIONS.items():
            score = sum(extension_counts.get(ext, 0) for ext in extensions)
            if score > 0:
                language_scores[lang] = score
        
        if not language_scores:
            return None
            
        return max(language_scores.items(), key=lambda x: x[1])[0]
    
    def _detect_framework(self, path: Path, language: str) -> Optional[str]:
        """Detect framework for the given language."""
        if language not in self.FRAMEWORK_INDICATORS:
            return None
        
        indicators = self.FRAMEWORK_INDICATORS[language]
        
        for framework, patterns in indicators.items():
            if self._check_patterns(path, patterns):
                return framework
                
        return None
    
    def _check_patterns(self, path: Path, patterns: List[str]) -> bool:
        """Check if any pattern matches in the repository."""
        for root, dirs, files in os.walk(path):
            # Check file names
            for file in files:
                file_lower = file.lower()
                if any(pattern.lower() in file_lower for pattern in patterns):
                    return True
                
                # Check file contents for imports/dependencies
                file_path = Path(root) / file
                if file_path.suffix in ['.py', '.js', '.ts', '.json', '.txt']:
                    try:
                        with open(file_path, 'r', encoding='utf-8') as f:
                            content = f.read()
                            if any(pattern in content for pattern in patterns):
                                return True
                    except (UnicodeDecodeError, PermissionError):
                        pass
            
            # Check directory names
            for dir_name in dirs:
                if any(pattern.lower() in dir_name.lower() for pattern in patterns):
                    return True
                    
        return False
    
    def _determine_test_framework(self, language: str, framework: Optional[str]) -> Optional[str]:
        """Determine recommended test framework."""
        if language not in self.TEST_FRAMEWORKS:
            return None
        
        frameworks = self.TEST_FRAMEWORKS[language]
        
        if framework and framework in frameworks:
            return frameworks[framework]
            
        return frameworks.get('default')
    
    def _detect_package_manager(self, path: Path, language: str) -> Optional[str]:
        """Detect package manager."""
        if language == 'python':
            if (path / 'poetry.lock').exists():
                return 'poetry'
            elif (path / 'Pipfile').exists():
                return 'pipenv'
            elif (path / 'requirements.txt').exists():
                return 'pip'
                
        elif language in ['javascript', 'typescript']:
            if (path / 'yarn.lock').exists():
                return 'yarn'
            elif (path / 'pnpm-lock.yaml').exists():
                return 'pnpm'
            elif (path / 'package-lock.json').exists():
                return 'npm'
                
        elif language == 'java':
            if (path / 'pom.xml').exists():
                return 'maven'
            elif (path / 'build.gradle').exists():
                return 'gradle'
                
        elif language == 'go':
            if (path / 'go.mod').exists():
                return 'go modules'
                
        return None
    
    def _detect_version(self, path: Path, language: str) -> Optional[str]:
        """Detect language version if possible."""
        try:
            if language == 'python':
                # Check for version in config files
                if (path / 'runtime.txt').exists():
                    with open(path / 'runtime.txt', 'r') as f:
                        content = f.read().strip()
                        if 'python' in content.lower():
                            return content.split('-')[-1]
                            
                # Check pyproject.toml
                if (path / 'pyproject.toml').exists():
                    with open(path / 'pyproject.toml', 'r') as f:
                        content = f.read()
                        if 'python' in content:
                            # Simple extraction, could be improved with toml parser
                            for line in content.split('\n'):
                                if 'python' in line.lower() and '=' in line:
                                    return line.split('=')[-1].strip().strip('"\'')
                                    
            elif language in ['javascript', 'typescript']:
                package_json = path / 'package.json'
                if package_json.exists():
                    with open(package_json, 'r') as f:
                        data = json.load(f)
                        if 'engines' in data and 'node' in data['engines']:
                            return data['engines']['node']
                            
        except Exception:
            pass
            
        return None
    
    def get_test_file_pattern(self, language: str, test_framework: Optional[str] = None) -> str:
        """Get the test file naming pattern for the language."""
        patterns = {
            'python': 'test_{filename}.py',
            'javascript': '{filename}.test.js',
            'typescript': '{filename}.test.ts',
            'java': '{filename}Test.java',
            'go': '{filename}_test.go',
        }
        
        return patterns.get(language, 'test_{filename}')
    
    def get_test_directory(self, language: str) -> str:
        """Get the standard test directory for the language."""
        directories = {
            'python': 'tests',
            'javascript': '__tests__',
            'typescript': '__tests__',
            'java': 'src/test/java',
            'go': '.',  # Go tests in same directory
        }
        
        return directories.get(language, 'tests')
