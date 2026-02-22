"""Text Processing Components."""


class TextChunker:
    """Chunk text into smaller pieces."""
    
    def __init__(self, chunk_size: int = 512, overlap: int = 50):
        self.chunk_size = chunk_size
        self.overlap = overlap
    
    def chunk(self, text: str) -> list[str]:
        """Split text into chunks."""
        chunks = []
        for i in range(0, len(text), self.chunk_size - self.overlap):
            chunks.append(text[i:i + self.chunk_size])
        return chunks


class Tokenizer:
    """Tokenize text."""
    
    def __init__(self):
        pass
    
    def tokenize(self, text: str) -> list[str]:
        """Split text into tokens."""
        return text.split()
    
    def count_tokens(self, text: str) -> int:
        """Count tokens in text."""
        return len(self.tokenize(text))


class Preprocessor:
    """Preprocess text."""
    
    def __init__(self):
        pass
    
    def clean(self, text: str) -> str:
        """Clean text."""
        return text.strip().lower()
    
    def normalize(self, text: str) -> str:
        """Normalize text."""
        return " ".join(text.split())
