"""Ingestion background tasks."""

from .celery_app import celery_app


@celery_app.task
def ingest_documents(documents: list) -> dict:
    """Ingest and process documents."""
    return {"status": "ingested", "count": len(documents)}


@celery_app.task
def update_embeddings(document_ids: list) -> dict:
    """Update embeddings for documents."""
    return {"status": "updated", "count": len(document_ids)}
