"""
مصنّفات AI: أولوية التنبيهات، نغمة/اتجاه، نوع المحتوى.
"""

import logging
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)


def _get_client():
    from core.ai import get_ai_cfg
    from core.ai.client import AIClient
    from configs.settings import settings
    cfg = get_ai_cfg(settings)
    return AIClient(cfg)


def classify_alert_urgency_ai(
    message: str,
    explanation: str = "",
    severity: str = "",
) -> Optional[str]:
    """
    تصنيف أولوية التنبيه: عاجل / عادي / منخفض.
    Returns: "urgent" | "normal" | "low" أو None عند الفشل.
    """
    try:
        from core.ai.feature_flags import get_ai_feature_enabled
        if not get_ai_feature_enabled("alert_urgency"):
            return None
        from pydantic import BaseModel, Field
        from core.ai.client import AIError

        class UrgencyOut(BaseModel):
            urgency: str = Field(description="urgent or normal or low")

        client = _get_client()
        system = (
            "أنت مساعد لتصنيف أولوية التنبيهات. أعد JSON فقط.\n"
            "البنية: {\"urgency\": \"urgent\" أو \"normal\" أو \"low\"}\n"
            "urgent=يتطلب تدخلاً فورياً، normal=متابعة عادية، low=معلومة فقط."
        )
        user = f"رسالة التنبيه: {message}\nتفسير: {explanation}\nشدة: {severity}\n\nصنّف الأولوية."
        out = client.generate_json(system=system, user=user, out_model=UrgencyOut)
        if out and getattr(out, "urgency", None):
            u = (getattr(out, "urgency") or "").strip().lower()
            if u in ("urgent", "normal", "low"):
                return u
            return "normal"
    except (AIError, Exception) as e:
        logger.debug("Alert urgency classification failed: %s", e)
    return None


def classify_sentiment_ai(text: str) -> Optional[str]:
    """
    تصنيف نغمة/اتجاه النص: محايد / سلبي / إيجابي / تحذيري.
    Returns: "neutral" | "negative" | "positive" | "warning" أو None.
    """
    try:
        from core.ai.feature_flags import get_ai_feature_enabled
        if not get_ai_feature_enabled("sentiment"):
            return None
        from pydantic import BaseModel, Field
        from core.ai.client import AIError

        class SentimentOut(BaseModel):
            sentiment: str = Field(description="neutral, negative, positive, or warning")

        client = _get_client()
        system = (
            "أنت مساعد لتصنيف نغمة النص. أعد JSON فقط.\n"
            "البنية: {\"sentiment\": \"neutral\" أو \"negative\" أو \"positive\" أو \"warning\"}."
        )
        user = f"النص:\n{(text or '')[:2000]}\n\nصنّف النغمة."
        out = client.generate_json(system=system, user=user, out_model=SentimentOut)
        if out and getattr(out, "sentiment", None):
            s = (getattr(out, "sentiment") or "").strip().lower()
            if s in ("neutral", "negative", "positive", "warning"):
                return s
            return "neutral"
    except (AIError, Exception) as e:
        logger.debug("Sentiment classification failed: %s", e)
    return None


def classify_content_type_ai(text: str) -> Optional[str]:
    """
    تصنيف نوع المحتوى: خبر عاجل / تحليل / رأي / إعلان / تقرير.
    Returns: "breaking" | "analysis" | "opinion" | "ad" | "report" أو None.
    """
    try:
        from core.ai.feature_flags import get_ai_feature_enabled
        if not get_ai_feature_enabled("content_type"):
            return None
        from pydantic import BaseModel, Field
        from core.ai.client import AIError

        class ContentTypeOut(BaseModel):
            content_type: str = Field(description="breaking, analysis, opinion, ad, or report")

        client = _get_client()
        system = (
            "أنت مساعد لتصنيف نوع المحتوى الإخباري. أعد JSON فقط.\n"
            "البنية: {\"content_type\": \"breaking\" أو \"analysis\" أو \"opinion\" أو \"ad\" أو \"report\"}.\n"
            "breaking=خبر عاجل، analysis=تحليل، opinion=رأي، ad=إعلان، report=تقرير."
        )
        user = f"النص:\n{(text or '')[:2000]}\n\nصنّف نوع المحتوى."
        out = client.generate_json(system=system, user=user, out_model=ContentTypeOut)
        if out and getattr(out, "content_type", None):
            c = (getattr(out, "content_type") or "").strip().lower()
            if c in ("breaking", "analysis", "opinion", "ad", "report"):
                return c
            return "report"
    except (AIError, Exception) as e:
        logger.debug("Content type classification failed: %s", e)
    return None
