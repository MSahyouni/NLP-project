"""Local LLM Client Implementation."""

from .base_llm import BaseLLM


class LocalLLMClient(BaseLLM):
    """Local LLM client (e.g., Ollama, LLaMA)."""
    
    def __init__(self, model_path: str, base_url: str = "http://localhost:11434"):
        self.model_path = model_path
        self.base_url = base_url
    
    async def generate(self, prompt: str, **kwargs) -> str:
        """Generate text using local LLM."""
        # TODO: Implement local LLM generation
        return f"Generated from {self.model_path}"
    
    async def generate_with_context(self, prompt: str, context: str, **kwargs) -> str:
        """Generate with context."""
        full_prompt = f"Context:\n{context}\n\nQuery:\n{prompt}"
        return await self.generate(full_prompt, **kwargs)
