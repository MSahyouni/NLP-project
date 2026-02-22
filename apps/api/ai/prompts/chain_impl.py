"""Chain implementation for prompt chains."""


class Chain:
    """Base chain class."""
    
    def __init__(self):
        self.steps = []
    
    def add_step(self, step):
        """Add step to chain."""
        self.steps.append(step)
    
    async def run(self, *args, **kwargs):
        """Run the chain."""
        result = None
        for step in self.steps:
            if asyncio.iscoroutinefunction(step):
                result = await step(result, *args, **kwargs)
            else:
                result = step(result, *args, **kwargs)
        return result


import asyncio
