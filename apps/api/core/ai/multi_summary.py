"""
تلخيص متعدد المستندات — ملخص موحّد لعدة مستندات أو لحدث.
"""

import logging
from typing import List, Optional, Dict, Any

logger = logging.getLogger(__name__)


def summarize_documents_unified(
    documents: List[Any],
    max_chars_per_doc: int = 1500,
    max_total_chars: int = 8000,
) -> Optional[Dict[str, Any]]:
    """
    توليد ملخص موحّد من قائمة مستندات (عناوين + مقتطفات).
    documents: قائمة كائنات لها .title و .content (أو .description).
    Returns: {"summary": str, "confidence": int 0-100} أو None.
    """
    if not documents:
        return None
    try:
        from pydantic import BaseModel, Field
        from core.ai import get_ai_cfg
        from core.ai.client import AIClient, AIError

        class MultiSummaryOut(BaseModel):
            summary: str = Field(description="ملخص موحّد بالعربية")
            confidence: int = Field(100, ge=0, le=100)

        parts = []
        total = 0
        for i, doc in enumerate(documents[:30]):
            if total >= max_total_chars:
                break
            title = getattr(doc, "title", None) or getattr(doc, "id", "")
            content = getattr(doc, "content", None) or getattr(doc, "description", "") or ""
            snippet = (content or "")[:max_chars_per_doc]
            block = f"[{i+1}] {title}\n{snippet}"
            if total + len(block) > max_total_chars:
                block = block[: max_total_chars - total]
            parts.append(block)
            total += len(block)

        combined = "\n\n---\n\n".join(parts)
        if not combined.strip():
            return None

        from configs.settings import settings
        cfg = get_ai_cfg(settings)
        client = AIClient(cfg)
        system = (
            "أنت مساعد لكتابة ملخصات موحّدة. أعد JSON فقط.\n"
            "البنية: {\"summary\": \"ملخص موحّد بالعربية يجمع أبرز ما في النصوص\", \"confidence\": 0-100}."
        )
        user = f"النصوص التالية لمجموعة مستندات. اكتب ملخصاً واحداً بالعربية يجمع أبرز المعلومات:\n\n{combined[:12000]}"
        out = client.generate_json(system=system, user=user, out_model=MultiSummaryOut)
        if out and getattr(out, "summary", None):
            return {
                "summary": (getattr(out, "summary") or "").strip(),
                "confidence": min(100, max(0, int(getattr(out, "confidence", 70)))),
            }
    except (AIError, Exception) as e:
        logger.debug("Multi-document summary failed: %s", e)
    return None
