"""Milvus vector store client."""


class MilvusVectorStore:
    """Milvus vector store operations."""
    
    def __init__(self, host: str, port: int):
        self.host = host
        self.port = port
    
    async def add(self, collection: str, embeddings: list):
        """Add embeddings to collection."""
        pass
    
    async def search(self, collection: str, query: list, top_k: int = 5):
        """Search in collection."""
        pass
