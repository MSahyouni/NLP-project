"""Tokenizer for text processing."""


def tokenize(text: str) -> list[str]:
    """Tokenize text."""
    return text.split()


def count_tokens(text: str) -> int:
    """Count tokens in text."""
    return len(tokenize(text))
