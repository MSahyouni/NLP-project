"""AI Background Tasks."""

from .celery_app import celery_app


@celery_app.task
def process_document(document_id: str) -> dict:
    """Process a document for RAG indexing."""
    return {"status": "processed", "document_id": document_id}


@celery_app.task
def generate_embeddings(text: str) -> list:
    """Generate embeddings for text."""
    return [0.0] * 384
