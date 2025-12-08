#!/usr/bin/env python3
"""Validate tree-sitter grammar packages for AutoQA.

This script verifies that the required tree-sitter grammar packages are installed.
As of tree-sitter 0.23+, grammars are pre-built and installed via pip.
"""

import sys

def validate_grammars():
    """Validate that required grammar packages are installed."""
    print("=" * 80)
    print("Validating Tree-sitter Grammar Packages")
    print("=" * 80)
    
    required_packages = {
        "tree_sitter_python": "tree-sitter-python",
        "tree_sitter_javascript": "tree-sitter-javascript",
    }
    
    missing = []
    
    for module_name, package_name in required_packages.items():
        try:
            __import__(module_name)
            print(f"✓ {package_name} is installed")
        except ImportError:
            print(f"✗ {package_name} is NOT installed")
            missing.append(package_name)
    
    if missing:
        print("\n" + "=" * 80)
        print("ERROR: Missing grammar packages!")
        print("=" * 80)
        print("\nInstall with:")
        print(f"  poetry add {' '.join(missing)}")
        print("\nOr manually:")
        print(f"  pip install {' '.join(missing)}")
        return False
    
    print("\n" + "=" * 80)
    print("✓ All grammar packages are available!")
    print("=" * 80)
    return True


if __name__ == "__main__":
    success = validate_grammars()
    sys.exit(0 if success else 1)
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
