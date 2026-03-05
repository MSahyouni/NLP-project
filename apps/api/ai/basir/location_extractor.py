"""
AI Location Extractor (Cloud-friendly)

Goal:
- Extract a small set of geographic location mentions from Arabic/English text.
- Return structured JSON for safe downstream use (events clustering, UI).

Notes:
- This is meant to run on ingestion (offline-ish) or selectively, not per-page at large scale.
"""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field

from core.ai import AIClient, AIError, AIProviderConfig


class AILocation(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    country: Optional[str] = Field(None, max_length=80)
    region: Optional[str] = Field(None, max_length=80)
    confidence: float = Field(0.6, ge=0.0, le=1.0)


class AILocationExtraction(BaseModel):
    locations: List[AILocation] = Field(default_factory=list)


def _build_prompt(*, title: str, text: str, language: str) -> dict:
    system = (
        "أنت محلل OSINT. استخرج المواقع الجغرافية المذكورة صراحةً في النص.\n"
        "أعد JSON صالح فقط بدون أي نص إضافي.\n"
        "\n"
        "قواعد صارمة:\n"
        "- أخرج أماكن حقيقية فقط (بلد/مدينة/منطقة/عاصمة/محافظة).\n"
        "- لا تخمّن من اسم المصدر.\n"
        "- لا تكرر نفس المكان بصيغ مختلفة.\n"
        "- أعد 0 إلى 5 مواقع كحد أقصى.\n"
        "\n"
        "صيغة الإخراج:\n"
        '{ "locations": [ {"name":"...", "country":null, "region":null, "confidence":0.0-1.0}, ... ] }\n'
    )

    user = (
        f"language={language}\n"
        f"TITLE:\n{title}\n\n"
        f"TEXT (snippet):\n{text}\n\n"
        "أعد JSON فقط."
    )
    return {"system": system, "user": user}


def extract_locations_ai(
    cfg: AIProviderConfig,
    *,
    title: str,
    text: str,
    language: str = "ar",
    timeout_s: int = 45,
) -> AILocationExtraction:
    """
    Extract locations via configured AI provider.
    """
    # Force a sane timeout for this call; keep retries off for UI/ingestion stability.
    try:
        cfg2 = cfg.model_copy(update={"timeout_s": int(timeout_s), "max_retries": 0})
    except Exception:
        cfg2 = cfg

    p = _build_prompt(title=title or "", text=text or "", language=language or "ar")
    client = AIClient(cfg2)
    return client.generate_json(system=p["system"], user=p["user"], out_model=AILocationExtraction)

