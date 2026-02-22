"""AI Engine Core - LLM Abstraction."""

from abc import ABC, abstractmethod
from typing import Optional, Dict, Any


class BaseLLM(ABC):
    """Base class for LLM implementations."""
    
    @abstractmethod
    async def generate(self, prompt: str, **kwargs) -> str:
        """Generate text from prompt."""
        pass
    
    @abstractmethod
    async def generate_with_context(self, prompt: str, context: str, **kwargs) -> str:
        """Generate text with context."""
        pass
