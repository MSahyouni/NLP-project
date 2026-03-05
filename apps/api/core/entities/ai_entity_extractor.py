"""
AI-backed entity extraction (NER) — same interface as entity_extraction_service.
Returns List[ExtractedMention]. Used when AI_ENTITY_EXTRACTION_USE_AI is True.
"""

from __future__ import annotations

import logging
import re
from typing import List, Literal, Set, Tuple

from pydantic import BaseModel, Field, field_validator

from core.entities.entity_extraction_service import ExtractedMention
from core.ai import get_ai_cfg
from core.ai.client import AIClient, AIError
from configs.settings import settings

logger = logging.getLogger(__name__)

EntityType = Literal["person", "org", "location"]

# خريطة تطبيع: قيم قد يُرجعها النموذج -> القيم المعتمدة
_ENTITY_TYPE_ALIASES = {
    "organization": "org",
    "organisation": "org",
    "person": "person",
    "org": "org",
    "location": "location",
    "place": "location",
    "geo": "location",
}


class AIEntityItem(BaseModel):
    entity_type: EntityType
    name: str = Field(..., min_length=1)
    confidence: float = Field(0.8, ge=0.0, le=1.0)

    @field_validator("entity_type", mode="before")
    @classmethod
    def normalize_entity_type(cls, v: object) -> str:
        if not isinstance(v, str):
            return "org"
        key = v.strip().lower()
        return _ENTITY_TYPE_ALIASES.get(key, "org")


class AIEntityExtraction(BaseModel):
    entities: List[AIEntityItem] = Field(default_factory=list)


def _find_span(text: str, name: str) -> Tuple[int, int]:
    """Find first occurrence of name in text (normalized spaces). Returns (start, end)."""
    if not name or not text:
        return 0, len(name or "")
    n = name.strip()
    # try exact then normalized (collapse spaces)
    for needle in [n, re.sub(r"\s+", " ", n)]:
        idx = text.find(needle)
        if idx != -1:
            return idx, idx + len(needle)
    return 0, len(n)


def extract_mentions_ai(text: str, *, max_mentions: int = 50) -> List[ExtractedMention]:
    """
    Extract entity mentions using AI. Same return type as entity_extraction_service.extract_mentions.
    On AI failure returns empty list (caller can fall back to rule-based).
    """
    if not getattr(settings, "AI_ENTITY_EXTRACTION_USE_AI", True):
        return []
    if not (text or "").strip():
        return []
    snippet = (text or "").strip()[:6000]
    try:
        cfg = get_ai_cfg(settings)
        client = AIClient(cfg)
        system = (
            "أنت مستخرج كيانات من النص. أعد JSON فقط بدون أي شرح.\n"
            "البنية: {\"entities\": [{\"entity_type\": \"person\"|\"org\"|\"location\", \"name\": \"الاسم كما في النص\", \"confidence\": 0.0-1.0}, ...]}\n"
            "استخرج أسماء الأشخاص والمؤسسات والمواقع الجغرافية. لا تخترع كيانات غير موجودة في النص."
        )
        user = f"النص:\n{snippet}\n\nأعد JSON بالكيانات المستخرجة فقط."
        out = client.generate_json(system=system, user=user, out_model=AIEntityExtraction)
    except AIError as e:
        logger.debug("AI entity extraction failed, use rule-based: %s", e)
        return []
    except Exception as e:
        logger.warning("AI entity extraction error: %s", e)
        return []

    mentions: List[ExtractedMention] = []
    seen: Set[Tuple[str, str]] = set()
    for item in (out.entities or [])[:max_mentions]:
        name = (item.name or "").strip()
        if not name:
            continue
        key = (item.entity_type, name.lower())
        if key in seen:
            continue
        seen.add(key)
        start, end = _find_span(text, name)
        mentions.append(
            ExtractedMention(
                entity_type=item.entity_type,
                canonical_name=name,
                span_text=name,
                start_offset=start,
                end_offset=end,
                confidence=float(item.confidence),
            )
        )
    return mentions[:max_mentions]
