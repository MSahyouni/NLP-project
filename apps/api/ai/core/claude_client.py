"""Claude Client Implementation."""

from .base_llm import BaseLLM
import anthropic


class ClaudeClient(BaseLLM):
    """Anthropic Claude client."""
    
    def __init__(self, api_key: str, model: str = "claude-3-sonnet-20240229"):
        self.api_key = api_key
        self.model = model
        self.client = anthropic.Anthropic(api_key=api_key)
    
    async def generate(self, prompt: str, **kwargs) -> str:
        """Generate text using Claude."""
        message = self.client.messages.create(
            model=self.model,
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}],
            **kwargs
        )
        return message.content[0].text
    
    async def generate_with_context(self, prompt: str, context: str, **kwargs) -> str:
        """Generate with context."""
        full_prompt = f"Context:\n{context}\n\nQuery:\n{prompt}"
        return await self.generate(full_prompt, **kwargs)
