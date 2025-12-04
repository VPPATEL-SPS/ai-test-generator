"""Auto Test Generator - Generate unit tests automatically using AWS Bedrock and LangChain."""

__version__ = "1.0.0"

from .config import TestGeneratorConfig
from .orchestrator import TestGeneratorOrchestrator
from .language_detector import LanguageDetector, LanguageInfo

__all__ = [
    "TestGeneratorConfig",
    "TestGeneratorOrchestrator",
    "LanguageDetector",
    "LanguageInfo",
]
