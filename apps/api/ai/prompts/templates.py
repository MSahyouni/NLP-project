"""Prompt Templates and Chain."""

from typing import Dict, Any


class PromptTemplate:
    """Prompt template."""
    
    def __init__(self, template: str):
        self.template = template
    
    def format(self, **kwargs) -> str:
        """Format template with variables."""
        return self.template.format(**kwargs)


class PromptChain:
    """Chain of prompts for multi-step processing."""
    
    def __init__(self):
        self.steps = []
    
    def add_step(self, name: str, template: PromptTemplate) -> None:
        """Add a step to the chain."""
        self.steps.append({"name": name, "template": template})
    
    async def execute(self, llm, initial_input: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the chain."""
        context = initial_input.copy()
        
        for step in self.steps:
            prompt = step["template"].format(**context)
            response = await llm.generate(prompt)
            context[step["name"]] = response
        
        return context
