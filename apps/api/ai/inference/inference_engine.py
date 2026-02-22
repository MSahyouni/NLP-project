"""AI Inference engine orchestration."""


class InferenceEngine:
    """Orchestrate LLM and RAG."""
    
    def __init__(self, llm, rag_engine):
        self.llm = llm
        self.rag_engine = rag_engine
    
    async def infer(self, query: str) -> str:
        """Run inference with RAG."""
        context = await self.rag_engine.retrieve(query)
        response = await self.llm.generate_with_context(query, context)
        return response


class ResponseParser:
    """Parse LLM responses."""
    
    @staticmethod
    def parse_json(response: str) -> dict:
        """Parse JSON response."""
        import json
        try:
            return json.loads(response)
        except json.JSONDecodeError:
            return {"raw": response}
