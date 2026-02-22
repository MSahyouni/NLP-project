"""Domain entities for business models."""


class User:
    """User entity."""
    def __init__(self, id: str, email: str, name: str):
        self.id = id
        self.email = email
        self.name = name


class Conversation:
    """Conversation entity."""
    def __init__(self, id: str, user_id: str, title: str):
        self.id = id
        self.user_id = user_id
        self.title = title
        self.messages = []
