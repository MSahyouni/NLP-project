"""Model Factory for LLM instantiation."""

from typing import Optional
from .base_llm import BaseLLM
from .gpt_client import GPTClient
from .claude_client import ClaudeClient
from .local_llm import LocalLLMClient


class ModelFactory:
    """Factory for creating LLM instances."""
    
    @staticmethod
    def create_model(
        provider: str,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        **kwargs
    ) -> BaseLLM:
        """Create an LLM instance."""
        
        if provider == "openai":
            return GPTClient(api_key=api_key, model=model or "gpt-3.5-turbo")
        
        elif provider == "anthropic":
            return ClaudeClient(api_key=api_key, model=model or "claude-3-sonnet-20240229")
        
        elif provider == "local":
            return LocalLLMClient(model_path=model or "llama:latest")
        
        else:
            raise ValueError(f"Unknown provider: {provider}")
