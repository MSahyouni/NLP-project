"""
إصدارات الـ prompts — لتتبع التغييرات والمراجعة عند التدهور.
Prompt versions: tag prompts for review and rollback.
"""

from typing import Dict

# عند تعديل أي prompt رئيسي، حدّث الإصدار هنا لتسهيل المقارنة والانحدار.
PROMPT_VERSIONS: Dict[str, str] = {
    "autopilot": "v1",
    "evidence_relevance": "v1",
    "event_rank": "v1",
    "entity_extraction": "v1",
    "event_summary": "v1",
    "alert_explain": "v1",
    "alert_urgency": "v1",
    "brief": "v1",
    "quality_gate": "v1",
    "source_tier": "v1",
    "query_expansion": "v1",
    "narrative_semantic": "v1",
    "sentiment": "v1",
    "content_type": "v1",
    "multi_summary": "v1",
}


def get_prompt_version(name: str) -> str:
    """إرجاع إصدار الـ prompt للمهمة المحددة."""
    return PROMPT_VERSIONS.get(name, "unknown")


def get_all_versions() -> Dict[str, str]:
    """إرجاع كل الإصدارات (للعرض في /api/ai/health أو لوحة المراقبة)."""
    return dict(PROMPT_VERSIONS)
