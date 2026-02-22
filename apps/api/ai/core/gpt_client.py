"""GPT Client Implementation."""

from .base_llm import BaseLLM
import openai


class GPTClient(BaseLLM):
    """OpenAI GPT client."""
    
    def __init__(self, api_key: str, model: str = "gpt-3.5-turbo"):
        self.api_key = api_key
        self.model = model
        openai.api_key = api_key
    
    async def generate(self, prompt: str, **kwargs) -> str:
        """Generate text using GPT."""
        response = await openai.ChatCompletion.acreate(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            **kwargs
        )
        return response.choices[0].message.content
    
    async def generate_with_context(self, prompt: str, context: str, **kwargs) -> str:
        """Generate with context."""
        full_prompt = f"Context:\n{context}\n\nQuery:\n{prompt}"
        return await self.generate(full_prompt, **kwargs)
