"""Text preprocessor."""


def clean(text: str) -> str:
    """Clean text."""
    return text.strip().lower()


def normalize(text: str) -> str:
    """Normalize text."""
    return " ".join(text.split())
