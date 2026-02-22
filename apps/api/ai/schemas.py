"""AI Engine Schemas and Contracts."""

from pydantic import BaseModel
from typing import Optional, List


class AIMessage(BaseModel):
    """AI message contract."""
    role: str
    content: str
    timestamp: Optional[str] = None


class AIContext(BaseModel):
    """AI context contract."""
    conversation_id: str
    messages: List[AIMessage]
    metadata: dict = {}
