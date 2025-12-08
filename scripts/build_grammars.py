#!/usr/bin/env python3
"""Build tree-sitter grammar files for AutoQA.

This script downloads and compiles tree-sitter grammars for Python and JavaScript.
"""

import os
import subprocess
import sys
from pathlib import Path

try:
    from tree_sitter import Language
except ImportError:
    print("ERROR: tree-sitter not installed")
    print("Install with: pip install tree-sitter")
    sys.exit(1)


def run_command(cmd, cwd=None):
    """Run a shell command."""
    print(f"Running: {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"ERROR: {result.stderr}")
        return False
    return True


def clone_grammar(name, url, temp_dir):
    """Clone a tree-sitter grammar repository."""
    repo_path = temp_dir / name
    if repo_path.exists():
        print(f"Repository {name} already exists, skipping clone")
        return repo_path
    
    print(f"Cloning {name}...")
    if not run_command(["git", "clone", url, str(repo_path)]):
        raise RuntimeError(f"Failed to clone {name}")
    return repo_path


def build_grammars():
    """Build tree-sitter grammars."""
    project_root = Path(__file__).parent.parent  # Go up to project root
    grammars_dir = project_root / "grammars"
    temp_dir = project_root / ".temp_grammars"
    
    # Create directories
    grammars_dir.mkdir(exist_ok=True)
    temp_dir.mkdir(exist_ok=True)
    
    print("=" * 80)
    print("Building Tree-sitter Grammars for AutoQA")
    print("=" * 80)
    
    # Grammar repositories
    grammars = {
        "python": "https://github.com/tree-sitter/tree-sitter-python",
        "javascript": "https://github.com/tree-sitter/tree-sitter-javascript",
    }
    
    # Clone repositories
    repos = {}
    for name, url in grammars.items():
        try:
            repos[name] = clone_grammar(f"tree-sitter-{name}", url, temp_dir)
        except Exception as e:
            print(f"ERROR: Failed to clone {name}: {e}")
            sys.exit(1)
    
    # Build each grammar
    print("\n" + "=" * 80)
    print("Compiling grammars...")
    print("=" * 80)
    
    for name, repo_path in repos.items():
        output_file = grammars_dir / f"tree-sitter-{name}.so"
        print(f"\nBuilding {name}...")
        
        try:
            # For tree-sitter 0.23+, use Language.build() method
            lang = Language.build(str(repo_path), str(output_file))
            print(f"✓ Successfully built {name} grammar: {output_file}")
        except Exception as e:
            print(f"✗ Failed to build {name} grammar: {e}")
            sys.exit(1)
    
    # Cleanup
    print("\n" + "=" * 80)
    print("Cleaning up temporary files...")
    print("=" * 80)
    
    import shutil
    shutil.rmtree(temp_dir, ignore_errors=True)
    
    print("\n" + "=" * 80)
    print("✓ Grammar build complete!")
    print("=" * 80)
    print(f"\nGrammar files installed in: {grammars_dir}")
    print("\nAvailable grammars:")
    for grammar_file in grammars_dir.glob("*.so"):
        print(f"  - {grammar_file.name}")
    print("\nYou can now run AutoQA:")
    print("  poetry run python -m src.main --repo_url <url>")


if __name__ == "__main__":
    try:
        build_grammars()
    except KeyboardInterrupt:
        print("\n\nInterrupted by user")
        sys.exit(130)
    except Exception as e:
        print(f"\nFATAL ERROR: {e}")
        sys.exit(1)
