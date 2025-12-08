"""AutoQA - Production-grade automated test generator."""

__version__ = "0.1.0"
__author__ = "AutoQA Team"
__email__ = "team@autoqa.dev"
__license__ = "MIT"

from autoqa.generation.agent import TestGenerationAgent
from autoqa.parsing.parser import CodeParser
from autoqa.rag_engine.rag_engine import RAGEngine
from autoqa.sandbox.runner import TestRunner

__all__ = [
    "TestGenerationAgent",
    "CodeParser",
    "RAGEngine",
    "TestRunner",
]
