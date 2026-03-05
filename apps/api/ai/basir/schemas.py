"""
AI Schemas - Pydantic models لمخرجات AI
Pydantic models for AI outputs
"""
from __future__ import annotations

from typing import List, Literal, Optional
from datetime import datetime
from pydantic import BaseModel, Field, conint, field_validator


def _coerce_confidence_percent(v) -> int:
    """
    Coerce confidence into an int percent (0-100).

    Accepts:
    - 0..1 floats (e.g. 0.44) -> 44
    - 0..100 numbers (e.g. 44, 44.0) -> 44
    - strings like "44", "44%", "0.44"
    """
    if v is None:
        return 50
    if isinstance(v, bool):
        return 100 if v else 0
    if isinstance(v, str):
        s = v.strip()
        if not s:
            return 50
        s = s.replace("%", "").strip()
        try:
            v = float(s)
        except Exception:
            return 50
    try:
        num = float(v)
    except Exception:
        return 50

    if 0.0 <= num <= 1.0 and (num % 1 != 0):
        num = num * 100.0
    n = int(round(num))
    if n < 0:
        return 0
    if n > 100:
        return 100
    return n


class EvidenceItem(BaseModel):
    doc_id: str = Field(..., description="Document ID from storage")
    source: Optional[str] = None
    published_at: Optional[str] = None  # ISO string preferred
    url: Optional[str] = None


class AISummaryEvent(BaseModel):
    what_happened: str = Field(..., min_length=10)
    where: str = Field(..., min_length=2)
    who: List[str] = Field(default_factory=list, description="Key actors/entities")
    why_it_matters: str = Field(..., min_length=10)
    confidence: conint(ge=0, le=100) = 50
    evidence: List[EvidenceItem] = Field(default_factory=list)
    caveats: List[str] = Field(default_factory=list)

    @field_validator("confidence", mode="before")
    @classmethod
    def _coerce_confidence(cls, v):
        return _coerce_confidence_percent(v)


class AIExplainAlert(BaseModel):
    why_now: str = Field(..., min_length=10)
    what_changed: List[str] = Field(default_factory=list)
    key_evidence: List[str] = Field(default_factory=list)
    risks: List[str] = Field(default_factory=list)
    next_questions: List[str] = Field(default_factory=list)
    confidence: conint(ge=0, le=100) = 50

    @field_validator("confidence", mode="before")
    @classmethod
    def _coerce_confidence(cls, v):
        return _coerce_confidence_percent(v)


class BriefAlert(BaseModel):
    """تنبيه في التقرير الموجز (Legacy compatibility)"""
    id: str
    severity: str
    summary: str
    recommendation: str


class BriefEvent(BaseModel):
    """حدث في التقرير الموجز (Legacy compatibility)"""
    id: str
    title: str
    summary: str
    confidence: conint(ge=0, le=100)


class AIBrief(BaseModel):
    """تقرير موجز AI (New format - strings)"""
    title: str
    period: str  # e.g. "2026-01-26"
    executive_summary: str = Field(..., min_length=30)
    top_alerts: List[str] = Field(default_factory=list)
    top_events: List[str] = Field(default_factory=list)
    recommended_monitoring_actions: List[str] = Field(default_factory=list)
    confidence: conint(ge=0, le=100) = 50

    @field_validator("confidence", mode="before")
    @classmethod
    def _coerce_confidence(cls, v):
        return _coerce_confidence_percent(v)


# Legacy AIBrief format (for backward compatibility with API)
class LegacyAIBrief(BaseModel):
    """تقرير موجز AI (Legacy format - structured)"""
    executive_summary: str = Field(..., description="ملخص تنفيذي")
    top_alerts: List[BriefAlert] = Field(default_factory=list)
    top_events: List[BriefEvent] = Field(default_factory=list)
    recommended_actions: List[str] = Field(default_factory=list)
    confidence_assessment: str = Field(..., description="تقييم عام للثقة")
    generated_at: Optional[datetime] = Field(default_factory=datetime.now)


class AIProviderConfig(BaseModel):
    provider: Literal["ollama", "openai"] = "ollama"
    model: str = "phi"  # ollama model name OR openai model
    base_url: str = "http://localhost:11434"  # ollama default
    api_key: Optional[str] = None  # openai
    timeout_s: int = 20
    max_retries: int = 2


# Backward compatibility aliases
EventSummary = AISummaryEvent
AlertExplanation = AIExplainAlert
