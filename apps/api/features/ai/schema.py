from pydantic import BaseModel, Field
from typing import List, Optional


class ChatRequest(BaseModel):
    """Chat request schema."""
    message: str = Field(..., min_length=1, max_length=5000)
    conversation_id: Optional[str] = None


class ChatResponse(BaseModel):
    """Chat response schema."""
    response: str
    conversation_id: str
    sources: Optional[List[dict]] = None


class RAGRequest(BaseModel):
    """RAG request schema."""
    query: str = Field(..., min_length=1, max_length=5000)
    top_k: int = Field(default=5, ge=1, le=50)


class RAGResponse(BaseModel):
    """RAG response schema."""
    results: List[dict]
    scores: List[float]
