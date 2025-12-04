"""File utilities for test generation."""
import os
from pathlib import Path
from typing import List, Set
import pathspec


class FileManager:
    """Manages file operations for test generation."""
    
    def __init__(self, repo_path: str, ignore_file: str = ".testignore"):
        """
        Initialize file manager.
        
        Args:
            repo_path: Path to repository
            ignore_file: Name of ignore patterns file
        """
        self.repo_path = Path(repo_path)
        self.ignore_file = ignore_file
        self.ignore_spec = self._load_ignore_patterns()
    
    def _load_ignore_patterns(self) -> pathspec.PathSpec:
        """Load ignore patterns from .testignore file."""
        ignore_path = self.repo_path / self.ignore_file
        
        patterns = []
        
        # Default patterns (always ignore)
        default_patterns = [
            '.git/',
            '__pycache__/',
            '*.pyc',
            '.pytest_cache/',
            'node_modules/',
            'venv/',
            'env/',
        ]
        patterns.extend(default_patterns)
        
        # Load custom patterns from file
        if ignore_path.exists():
            with open(ignore_path, 'r') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#'):
                        patterns.append(line)
        
        return pathspec.PathSpec.from_lines('gitwildmatch', patterns)
    
    def get_source_files(self, target_path: str = None, language: str = 'python') -> List[str]:
        """
        Get list of source files to generate tests for.
        
        Args:
            target_path: Specific path to scan (relative to repo_path)
            language: Programming language to filter by
            
        Returns:
            List of absolute file paths
        """
        search_path = self.repo_path / target_path if target_path else self.repo_path
        
        # Extension mapping
        extensions = {
            'python': ['.py'],
            'javascript': ['.js', '.jsx'],
            'typescript': ['.ts', '.tsx'],
            'java': ['.java'],
            'go': ['.go'],
        }
        
        valid_extensions = extensions.get(language, ['.py'])
        
        source_files = []
        
        for root, dirs, files in os.walk(search_path):
            # Get relative path for ignore checking
            rel_root = Path(root).relative_to(self.repo_path)
            
            # Filter out ignored directories
            dirs[:] = [
                d for d in dirs 
                if not self.ignore_spec.match_file(str(rel_root / d))
            ]
            
            for file in files:
                file_path = Path(root) / file
                rel_file_path = file_path.relative_to(self.repo_path)
                
                # Check if file should be ignored
                if self.ignore_spec.match_file(str(rel_file_path)):
                    continue
                
                # Check if file has valid extension
                if file_path.suffix in valid_extensions:
                    source_files.append(str(file_path))
        
        return sorted(source_files)
    
    def create_test_file_path(
        self, 
        source_file: str, 
        test_dir: str,
        pattern: str
    ) -> Path:
        """
        Create test file path based on source file.
        
        Args:
            source_file: Source file path
            test_dir: Test directory name
            pattern: Test file naming pattern
            
        Returns:
            Path to test file
        """
        source_path = Path(source_file)
        
        # Get relative path from repo root
        try:
            rel_path = source_path.relative_to(self.repo_path)
        except ValueError:
            # If not relative to repo, use just the filename
            rel_path = source_path
        
        # Create test filename
        test_filename = pattern.replace('{filename}', source_path.stem)
        
        # Create test directory structure
        test_file_dir = self.repo_path / test_dir / rel_path.parent
        test_file_path = test_file_dir / test_filename
        
        return test_file_path
    
    def write_test_file(self, test_path: Path, content: str) -> None:
        """
        Write test file to disk.
        
        Args:
            test_path: Path to test file
            content: Test code content
        """
        # Create directories if they don't exist
        test_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Write test file
        with open(test_path, 'w', encoding='utf-8') as f:
            f.write(content)
    
    def get_relative_path(self, file_path: str) -> str:
        """Get relative path from repo root."""
        try:
            return str(Path(file_path).relative_to(self.repo_path))
        except ValueError:
            return str(file_path)
