"""
AI Module - واجهة موحدة لجميع مهام AI
Unified AI interface
"""

from core.ai.schemas import (
    AIProviderConfig,
    AISummaryEvent,
    AIExplainAlert,
    AIBrief,
    EvidenceItem,
    # Backward compatibility
    EventSummary,
    AlertExplanation,
)
from core.ai.client import (
    AIClient,
    summarize_event,
    explain_alert,
    build_brief,
    AIError,
)


def get_ai_cfg(settings) -> AIProviderConfig:
    """
    بناء AIProviderConfig من settings
    
    Helper function لبناء config من settings
    """
    # استخدام AI_* settings الجديدة أو OLLAMA_* القديمة للتوافق
    provider = getattr(settings, "AI_PROVIDER", "ollama")
    
    # Model: AI_MODEL أولاً، ثم OLLAMA_MODEL
    model = getattr(settings, "AI_MODEL", None)
    # إذا لم يُحدَّد AI_MODEL صراحةً (env/override)، نستخدم OLLAMA_MODEL للتوافق
    fields_set = getattr(settings, "model_fields_set", set()) or set()
    if (not model or model == "phi") and ("AI_MODEL" not in fields_set):  # الافتراضي أو غير محدد
        model = getattr(settings, "OLLAMA_MODEL", "phi")
    
    # Base URL: AI_BASE_URL أولاً، ثم OLLAMA_API_URL
    base_url = getattr(settings, "AI_BASE_URL", None)
    # إذا تم تحديد AI_BASE_URL صراحةً، لا نقوم باستبداله بـ OLLAMA_API_URL
    if (not base_url or base_url == "http://localhost:11434") and ("AI_BASE_URL" not in fields_set):
        base_url = getattr(settings, "OLLAMA_API_URL", None) or "http://localhost:11434"
    
    # API Key: OPENAI_API_KEY أولاً، ثم OLLAMA_API_KEY
    api_key = getattr(settings, "OPENAI_API_KEY", None)
    if not api_key:
        api_key = getattr(settings, "OLLAMA_API_KEY", None)
    
    timeout = getattr(settings, "AI_TIMEOUT", 20)
    max_retries = getattr(settings, "AI_MAX_RETRIES", 2)
    
    return AIProviderConfig(
        provider=provider,
        model=model,
        base_url=base_url,
        api_key=api_key,
        timeout_s=timeout,
        max_retries=max_retries,
    )


__all__ = [
    "AIProviderConfig",
    "AISummaryEvent",
    "AIExplainAlert",
    "AIBrief",
    "EvidenceItem",
    "AIClient",
    "summarize_event",
    "explain_alert",
    "build_brief",
    "get_ai_cfg",
    "AIError",
    # Backward compatibility
    "EventSummary",
    "AlertExplanation",
]
