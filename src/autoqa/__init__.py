"""AutoQA - Production-grade automated test generator."""

__version__ = "0.1.0"
__author__ = "AutoQA Team"
__email__ = "team@autoqa.dev"
__license__ = "MIT"

from src.autoqa.ingestion import GitHubIngester
from src.autoqa.parsing import ASTParser
from src.autoqa.rag_engine import RAGEngine
from src.autoqa.generation import TestGenerator
from src.autoqa.sandbox import SandboxExecutor

__all__ = [
    "GitHubIngester",
    "ASTParser",
    "RAGEngine",
    "TestGenerator",
    "SandboxExecutor",
]
