"""
Search helpers: query expansion via AI, optional semantic re-rank.
"""

from __future__ import annotations

import logging
from typing import Callable, List, Optional

logger = logging.getLogger(__name__)


def expand_search_query_ai(query: str) -> List[str]:
    """
    Expand search query with synonyms/related terms via AI.
    Returns [original_query, term2, term3, ...] for OR-style search.
    When AI is disabled or fails, returns [query].
    """
    if not (query or "").strip():
        return []
    query = query.strip()
    try:
        from configs.settings import settings
        if not getattr(settings, "AI_SEARCH_QUERY_EXPANSION", False):
            return [query]
    except Exception:
        return [query]
    try:
        from pydantic import BaseModel, Field
        from core.ai import get_ai_cfg
        from core.ai.client import AIClient, AIError
        from configs.settings import settings

        class QueryExpansion(BaseModel):
            terms: List[str] = Field(default_factory=list, description="كلمات أو عبارات للبحث، من 1 إلى 5")

        cfg = get_ai_cfg(settings)
        client = AIClient(cfg)
        system = (
            "أنت مساعد توسيع استعلام بحث. أعد JSON فقط: {\"terms\": [\"عبارة1\", \"عبارة2\", ...]}.\n"
            "أضف مرادفات أو تعبيرات قريبة من استعلام المستخدم (عربي/إنجليزي)، بدون شرح. 1–5 عناصر."
        )
        user = f"استعلام المستخدم: {query[:200]}\n\nأعد قائمة terms للبحث."
        out = client.generate_json(system=system, user=user, out_model=QueryExpansion)
        terms = list(getattr(out, "terms", None) or [])
        if not terms:
            return [query]
        seen = {query.lower()}
        result = [query]
        for t in terms:
            if not (t and isinstance(t, str)):
                continue
            t = t.strip()[:100]
            if t.lower() not in seen:
                seen.add(t.lower())
                result.append(t)
        return result[:6]
    except (AIError, Exception) as e:
        logger.debug("Query expansion failed: %s", e)
    return [query]


def semantic_rerank_documents(
    query: str,
    document_ids: List[str],
    get_document_text: Optional[Callable[[str], tuple]] = None,
    top_k: int = 20
) -> List[str]:
    """
    Re-rank document IDs by embedding similarity to query.
    get_document_text(id) -> (title, content_snippet).
    Returns reordered document_ids (top_k). When embeddings unavailable, returns original order.
    """
    if not query or not document_ids:
        return document_ids[:top_k]
    try:
        from configs.settings import settings
        if not getattr(settings, "AI_SEARCH_SEMANTIC", False):
            return document_ids[:top_k]
    except Exception:
        return document_ids[:top_k]
    try:
        from core.ai.embeddings import get_embedding_service
        svc = get_embedding_service()
        if not svc.is_available():
            return document_ids[:top_k]
        q_emb = svc.embed(query)
        if not q_emb:
            return document_ids[:top_k]
        scored = []
        for doc_id in document_ids[:100]:
            title, snippet = ("", "")
            if get_document_text:
                try:
                    title, snippet = get_document_text(doc_id)
                except Exception:
                    pass
            text = f"{title} {snippet}"[:1500]
            d_emb = svc.embed(text)
            if d_emb:
                sim = svc.cosine_similarity(q_emb, d_emb)
                scored.append((sim, doc_id))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [doc_id for _, doc_id in scored[:top_k]]
    except Exception as e:
        logger.debug("Semantic rerank failed: %s", e)
    return document_ids[:top_k]


def semantic_rerank_with_stored(
    session: "Session",
    query: str,
    document_ids: List[str],
    get_document_text: Optional[Callable[[str], tuple]] = None,
    top_k: int = 100,
) -> List[str]:
    """
    إعادة ترتيب معرفات المستندات حسب التشابه الدلالي مع الاستعلام،
    مع استخدام التضمينات المخزنة في document_embeddings عند الإمكان.
    """
    if not query or not document_ids:
        return document_ids[:top_k]
    try:
        from configs.settings import settings
        if not getattr(settings, "AI_SEARCH_SEMANTIC", False):
            return document_ids[:top_k]
    except Exception:
        return document_ids[:top_k]
    try:
        from core.ai.embeddings import get_embedding_service
        from core.ai.document_embeddings import get_embeddings_bulk, get_or_create_embedding

        svc = get_embedding_service()
        if not svc.is_available():
            return document_ids[:top_k]
        q_emb = svc.embed(query)
        if not q_emb:
            return document_ids[:top_k]

        ids_slice = document_ids[:top_k]
        stored = get_embeddings_bulk(session, ids_slice)
        scored = []
        for doc_id in ids_slice:
            d_emb = stored.get(doc_id)
            if d_emb is None and get_document_text:
                try:
                    title, snippet = get_document_text(doc_id)
                    text = f"{title} {snippet}"[:1500]
                    d_emb = get_or_create_embedding(session, doc_id, text, embed_svc=svc)
                except Exception:
                    pass
            if d_emb:
                sim = svc.cosine_similarity(q_emb, d_emb)
                scored.append((sim, doc_id))
        scored.sort(key=lambda x: x[0], reverse=True)
        ordered = [doc_id for _, doc_id in scored]
        for doc_id in ids_slice:
            if doc_id not in ordered:
                ordered.append(doc_id)
        return ordered[:top_k]
    except Exception as e:
        logger.debug("Semantic rerank with stored failed: %s", e)
    return document_ids[:top_k]
