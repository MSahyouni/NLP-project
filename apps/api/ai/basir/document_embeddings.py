"""
تخزين واسترجاع تضمينات المستندات للبحث الدلالي.
يُستخدم عند تفعيل AI_SEARCH_SEMANTIC.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from core.storage.database import DocumentEmbedding

logger = logging.getLogger(__name__)


def _current_model_version() -> str:
    try:
        from configs.settings import settings
        provider = getattr(settings, "AI_PROVIDER", "ollama")
        model = getattr(settings, "AI_EMBEDDING_MODEL", None) or getattr(settings, "AI_MODEL", "")
        return f"{provider}:{model}"
    except Exception:
        return "unknown"


def get_embeddings_bulk(
    session: Session,
    document_ids: List[str],
    model_version: Optional[str] = None,
) -> Dict[str, List[float]]:
    """
    جلب تضمينات مخزنة لعدد من المستندات.
    يُرجع قاموساً document_id -> قائمة أعداد (المتجه).
    """
    if not document_ids:
        return {}
    version = model_version or _current_model_version()
    rows = (
        session.query(DocumentEmbedding)
        .filter(DocumentEmbedding.document_id.in_(document_ids))
        .filter(DocumentEmbedding.model_version == version)
        .all()
    )
    out = {}
    for r in rows:
        try:
            vec = json.loads(r.embedding_json)
            if isinstance(vec, list):
                out[r.document_id] = [float(x) for x in vec]
        except Exception as e:
            logger.debug("Invalid embedding_json for doc %s: %s", r.document_id, e)
    return out


def get_or_create_embedding(
    session: Session,
    document_id: str,
    text: str,
    *,
    embed_svc=None,
    model_version: Optional[str] = None,
) -> Optional[List[float]]:
    """
    إرجاع متجه التضمين للمستند من التخزين، أو حسابه وتخزينه إن لم يكن موجوداً.
    """
    version = model_version or _current_model_version()
    existing = (
        session.query(DocumentEmbedding)
        .filter(DocumentEmbedding.document_id == document_id)
        .filter(DocumentEmbedding.model_version == version)
        .first()
    )
    if existing:
        try:
            return [float(x) for x in json.loads(existing.embedding_json)]
        except Exception:
            pass
    if not embed_svc:
        try:
            from core.ai.embeddings import get_embedding_service
            embed_svc = get_embedding_service()
        except Exception:
            return None
    if not text or not text.strip():
        return None
    vec = embed_svc.embed(text.strip()[:8000])
    if not vec:
        return None
    try:
        store_embedding(session, document_id, vec, version)
    except Exception as e:
        logger.debug("Store embedding failed for %s: %s", document_id, e)
    return vec


def store_embedding(
    session: Session,
    document_id: str,
    vector: List[float],
    model_version: Optional[str] = None,
) -> None:
    """حفظ متجه التضمين للمستند (إدراج أو تحديث)."""
    version = model_version or _current_model_version()
    existing = session.query(DocumentEmbedding).filter(DocumentEmbedding.document_id == document_id).first()
    payload = json.dumps([round(x, 6) for x in vector])
    if existing:
        existing.embedding_json = payload
        existing.model_version = version
        existing.updated_at = datetime.utcnow()
    else:
        session.add(
            DocumentEmbedding(
                document_id=document_id,
                embedding_json=payload,
                model_version=version,
                updated_at=datetime.utcnow(),
            )
        )
    try:
        session.flush()
    except Exception:
        session.rollback()
        raise
