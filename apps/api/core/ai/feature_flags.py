"""
تعطيل/تفعيل ميزات AI من الواجهة دون إعادة تشغيل.
Runtime feature flags: override AI_* settings in memory.
"""

from typing import Dict, Optional
import logging

logger = logging.getLogger(__name__)

# مفتاح الميزة -> اسم الإعداد في settings (للقراءة الافتراضية)
_FEATURE_TO_SETTING: Dict[str, str] = {
    "evidence_relevance": "AI_EVIDENCE_RELEVANCE_USE_AI",
    "source_intelligence": "AI_SOURCE_INTELLIGENCE_USE_AI",
    "event_suggest_title": "AI_EVENT_SUGGEST_TITLE",
    "entity_extraction": "AI_ENTITY_EXTRACTION_USE_AI",
    "event_linking": "AI_EVENT_LINKING_USE_AI",
    "quality_gate": "AI_QUALITY_GATE_USE_AI",
    "alert_urgency": "AI_ALERT_URGENCY_USE_AI",
    "sentiment": "AI_SENTIMENT_USE_AI",
    "content_type": "AI_CONTENT_TYPE_USE_AI",
}

_overrides: Dict[str, bool] = {}


def get_ai_feature_enabled(feature_key: str) -> bool:
    """
    هل الميزة مفعّلة؟ يُقرأ من التعطيل الديناميكي أولاً، ثم من الإعدادات.
    """
    if feature_key in _overrides:
        return _overrides[feature_key]
    try:
        from configs.settings import settings
        attr = _FEATURE_TO_SETTING.get(feature_key)
        if attr and hasattr(settings, attr):
            return bool(getattr(settings, attr))
    except Exception:
        pass
    return False


def set_ai_feature_enabled(feature_key: str, enabled: bool) -> None:
    """تعطيل أو تفعيل ميزة AI دون إعادة تشغيل."""
    _overrides[feature_key] = enabled
    logger.info("AI feature %s set to %s (runtime)", feature_key, enabled)


def clear_ai_feature_override(feature_key: str) -> None:
    """إلغاء التعطيل الديناميكي ليعود للاعتماد على الإعدادات."""
    if feature_key in _overrides:
        del _overrides[feature_key]


def list_ai_feature_flags() -> Dict[str, Dict[str, any]]:
    """قائمة الميزات مع حالتها الحالية (مفعّل من إعدادات أم من override)."""
    result = {}
    try:
        from configs.settings import settings
        for key, attr in _FEATURE_TO_SETTING.items():
            from_settings = bool(getattr(settings, attr, False))
            current = _overrides[key] if key in _overrides else from_settings
            result[key] = {
                "enabled": current,
                "from_override": key in _overrides,
                "setting_default": from_settings,
            }
    except Exception:
        pass
    return result
