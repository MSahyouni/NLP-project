"""
Embedding service for semantic similarity (clustering, dedup, search).
مع Ollama Cloud: يستخدم نفس AI_MODEL (لا حاجة لنموذج تضمينات محلي مثل nomic-embed-text).
"""

from __future__ import annotations

import logging
import math
from typing import List, Optional

from configs.settings import settings

logger = logging.getLogger(__name__)


def _cosine_similarity(a: List[float], b: List[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def get_embedding_service():
    """Return singleton EmbeddingService."""
    from core.ai.embeddings import EmbeddingService
    return EmbeddingService.get_instance()


class EmbeddingService:
    """Unified embedding service (Ollama or OpenAI)."""

    _instance: Optional["EmbeddingService"] = None

    @classmethod
    def get_instance(cls) -> "EmbeddingService":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self._provider = getattr(settings, "AI_PROVIDER", "ollama")
        em = getattr(settings, "AI_EMBEDDING_MODEL", None)
        if em:
            self._embedding_model = em
        elif self._provider == "openai":
            self._embedding_model = "text-embedding-3-small"
        else:
            # Ollama Cloud: استخدام نفس نموذج الدردشة (لا تنزيل nomic-embed-text محلياً)
            base = (getattr(settings, "AI_BASE_URL", "") or "").lower()
            if "ollama.com" in base:
                self._embedding_model = getattr(settings, "AI_MODEL", "gpt-oss:120b")
            else:
                self._embedding_model = "nomic-embed-text"  # محلي فقط إن رغبت
        self._enabled = bool(getattr(settings, "AI_USE_EMBEDDINGS", True))
        self._cache: dict = {}
        self._embeddings_unavailable: bool = False  # بعد 404 من Cloud لا نعيد المحاولة ولا نُسجّل تكراراً

    def is_available(self) -> bool:
        if not self._enabled:
            return False
        try:
            self.embed("test")
            return True
        except Exception as e:
            logger.debug("Embeddings not available: %s", e)
            return False

    def embed(self, text: str) -> List[float]:
        """Return embedding vector for one text. Empty list on failure."""
        if self._embeddings_unavailable:
            return []
        if not (text or text.strip()):
            return []
        text = text.strip()[:8000]  # limit length for API
        cache_key = text
        if cache_key in self._cache:
            return self._cache[cache_key]
        try:
            if self._provider == "openai":
                vec = self._embed_openai(text)
            else:
                vec = self._embed_ollama(text)
            if vec and len(self._cache) < 500:
                self._cache[cache_key] = vec
            return vec or []
        except Exception as e:
            if not self._embeddings_unavailable:
                logger.warning("Embedding failed for text len=%s: %s", len(text), e)
            return []

    def _embed_ollama(self, text: str) -> List[float]:
        from core.ai.ollama_client import get_ollama_client
        import requests
        client = get_ollama_client()
        url = f"{client.base_url.rstrip('/')}/api/embeddings"
        payload = {"model": self._embedding_model, "prompt": text}
        headers = client._get_headers()
        try:
            r = requests.post(url, json=payload, headers=headers, timeout=min(30, client.timeout))
            r.raise_for_status()
        except requests.exceptions.HTTPError as e:
            if e.response is not None and e.response.status_code == 404:
                self._embeddings_unavailable = True
                logger.info(
                    "Ollama Cloud لا يدعم /api/embeddings — تم تعطيل التضمينات لهذه الجلسة. "
                    "استخدم AI_USE_EMBEDDINGS=false في .env لتجنب المحاولات."
                )
            raise
        data = r.json()
        emb = data.get("embedding")
        return list(emb) if isinstance(emb, list) else []

    def _embed_openai(self, text: str) -> List[float]:
        api_key = getattr(settings, "OPENAI_API_KEY", None)
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY not set")
        try:
            from openai import OpenAI
            client = OpenAI(api_key=api_key)
            resp = client.embeddings.create(model=self._embedding_model, input=text)
            if resp.data and len(resp.data) > 0:
                return list(resp.data[0].embedding)
        except ImportError:
            import requests
            url = "https://api.openai.com/v1/embeddings"
            r = requests.post(
                url,
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={"model": self._embedding_model, "input": text},
                timeout=30,
            )
            r.raise_for_status()
            data = r.json()
            emb = (data.get("data") or [{}])[0].get("embedding")
            return list(emb) if isinstance(emb, list) else []
        return []

    def embed_batch(self, texts: List[str], batch_size: int = 10) -> List[List[float]]:
        """Return list of embeddings. On failure for one item, [] is appended."""
        out: List[List[float]] = []
        for i in range(0, len(texts), batch_size):
            chunk = texts[i : i + batch_size]
            for t in chunk:
                out.append(self.embed(t))
        return out

    @staticmethod
    def cosine_similarity(a: List[float], b: List[float]) -> float:
        return _cosine_similarity(a, b)
