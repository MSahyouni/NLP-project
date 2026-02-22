#!/usr/bin/env python3
"""Build embeddings for RAG."""

import sys
import os

# Add the api directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'apps', 'api'))

from ai.rag.embedder import Embedder, Indexer, VectorStore
from ai.processing.chunking import TextChunker


def build_embeddings(documents: list) -> None:
    """Build embeddings for documents."""
    print("🔄 Building embeddings...")
    
    # Initialize components
    embedder = Embedder()
    vector_store = VectorStore()
    indexer = Indexer(embedder, vector_store)
    chunker = TextChunker()
    
    # Process documents
    for doc in documents:
        chunks = chunker.chunk(doc["content"])
        for i, chunk in enumerate(chunks):
            doc_id = f"{doc['id']}_chunk_{i}"
            vector = embedder.embed(chunk)
            vector_store.add(
                doc_id,
                vector,
                metadata={"original_id": doc["id"], "chunk": i}
            )
    
    print(f"✅ Built embeddings for {len(documents)} documents")


if __name__ == "__main__":
    # Example documents
    sample_docs = [
        {"id": "doc1", "content": "This is a sample document about AI."},
        {"id": "doc2", "content": "Another document about machine learning."},
    ]
    
    build_embeddings(sample_docs)
