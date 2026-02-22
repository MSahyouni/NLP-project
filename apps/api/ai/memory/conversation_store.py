"""Conversation Store for Memory."""

from typing import List, Dict, Any, Optional
import json


class ConversationStore:
    """Store and retrieve conversations."""
    
    def __init__(self):
        self.conversations = {}
    
    def create(self, conversation_id: str) -> None:
        """Create a new conversation."""
        self.conversations[conversation_id] = {
            "id": conversation_id,
            "messages": [],
            "created_at": None
        }
    
    def add_message(self, conversation_id: str, role: str, content: str) -> None:
        """Add message to conversation."""
        if conversation_id not in self.conversations:
            self.create(conversation_id)
        
        self.conversations[conversation_id]["messages"].append({
            "role": role,
            "content": content,
            "timestamp": None
        })
    
    def get_messages(self, conversation_id: str) -> List[Dict[str, Any]]:
        """Get conversation messages."""
        if conversation_id not in self.conversations:
            return []
        
        return self.conversations[conversation_id]["messages"]
    
    def clear(self, conversation_id: str) -> None:
        """Clear conversation."""
        if conversation_id in self.conversations:
            self.conversations[conversation_id]["messages"] = []
