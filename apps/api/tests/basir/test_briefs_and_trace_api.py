"""
اختبارات API للتقارير الموجزة و Trace
Tests for build_brief_context, trace cache, وبنية التقرير
"""

import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime, timedelta

from core.reports.ai_brief import build_brief_context
from core.ai.schemas import LegacyAIBrief, BriefAlert, BriefEvent


@pytest.fixture
def minimal_brief():
    """تقرير موجز وهمي للاختبار"""
    return LegacyAIBrief(
        executive_summary="ملخص تنفيذي اختباري.",
        top_alerts=[BriefAlert(id="a1", severity="HIGH", summary="تنبيه اختباري", recommendation="مراقبة")],
        top_events=[BriefEvent(id="e1", title="حدث اختباري", summary="ملخص حدث", confidence=80)],
        recommended_actions=["توصية اختبار"],
        confidence_assessment="ثقة 85%",
    )


def test_build_brief_context_returns_expected_structure():
    """build_brief_context يعيد dict يحتوي stats, top_alert_items, top_event_items"""
    context = build_brief_context(period_hours=24)
    assert isinstance(context, dict)
    assert "stats" in context
    assert "top_alert_items" in context
    assert "top_event_items" in context
    assert context["stats"]["period_hours"] == 24
    assert "total_alerts" in context["stats"]
    assert "total_events" in context["stats"]
    assert "total_documents" in context["stats"]


def test_generate_ai_brief_returns_legacy_brief_with_mock():
    """generate_ai_brief يعيد LegacyAIBrief عند mock الـ AI"""
    from core.ai.schemas import AIBrief as NewAIBrief
    mock_return = NewAIBrief(
        title="تقرير اختباري",
        period="2026-02-02",
        executive_summary="ملخص تنفيذي من AI (ثلاثون حرفاً على الأقل للتحقق).",
        top_alerts=["تنبيه 1"],
        top_events=["حدث 1"],
        recommended_monitoring_actions=["توصية"],
        confidence=85,
    )
    with patch("core.reports.ai_brief.ai_build_brief_func", return_value=mock_return):
        from core.reports.ai_brief import generate_ai_brief
        brief = generate_ai_brief(period_hours=24)
    assert isinstance(brief, LegacyAIBrief)
    assert brief.executive_summary
    assert "top_alerts" in brief.model_dump()
    assert "top_events" in brief.model_dump()


def test_generate_ai_brief_cleans_ids_and_heading_artifacts():
    """ينظف executive_summary من Executive Summary ومعرفات UUID والـ id tokens."""
    from core.ai.schemas import AIBrief as NewAIBrief
    mock_return = NewAIBrief(
        title="تقرير اختباري",
        period="2026-03-05",
        executive_summary=(
            "Executive Summary: **هذا ملخص أولي** (id:f67d2d4d-921a-4748-85ae-5c17401cc959). "
            "التطور الثاني event_id=b5ea937e-d5fa-4679-b259-3c6ba6323ee9. "
            "التوصيف الثالث منطقي ويستند إلى المعطيات المتاحة."
        ),
        top_alerts=["إنذار مرتفع id=08bc5d01-f313-4f0e-80fb-9eb0f09ccc99"],
        top_events=["حدث رئيسي doc_id=08bc5d01-f313-4f0e-80fb-9eb0f09ccc99"],
        recommended_monitoring_actions=["متابعة المصدر id=f67d2d4d-921a-4748-85ae-5c17401cc959"],
        confidence=82,
    )
    fake_context = {
        "top_alert_items": [{"id": "a1", "severity": "HIGH", "type": "risk", "message": "x"}],
        "top_event_items": [{"id": "e1", "title": "حدث", "confidence": 80, "source_count": 2}],
        "stats": {
            "total_alerts": 1,
            "total_events": 1,
            "total_documents": 3,
            "avg_confidence": 0.8,
            "period_hours": 24,
            "sources": {"events": "db", "alerts": "db"},
        },
    }
    with patch("core.reports.ai_brief.build_brief_context", return_value=fake_context), patch("core.reports.ai_brief.ai_build_brief_func", return_value=mock_return):
        from core.reports.ai_brief import generate_ai_brief
        brief = generate_ai_brief(period_hours=24)

    assert "Executive Summary" not in brief.executive_summary
    assert "id=" not in brief.executive_summary.lower()
    assert "doc_id" not in brief.executive_summary.lower()
    assert "event_id" not in brief.executive_summary.lower()
    assert "f67d2d4d-921a-4748-85ae-5c17401cc959" not in brief.executive_summary
    assert brief.top_alerts and "id=" not in brief.top_alerts[0].summary.lower()
    assert brief.top_events and "doc_id" not in brief.top_events[0].summary.lower()
    assert brief.recommended_actions and "id=" not in brief.recommended_actions[0].lower()


def test_format_executive_summary_splits_long_comma_text():
    from core.reports.ai_brief import _format_executive_summary

    raw = (
        "شهدت الفترة تغيرات متسارعة في المشهد الإقليمي، مع ارتفاع وتيرة الخطاب السياسي، "
        "وتزايد الإشارات الإعلامية إلى مخاطر اقتصادية، واستمرار ضغوط سلاسل الإمداد، "
        "وبروز تحركات دبلوماسية متباينة، وعودة ملفات أمن الطاقة إلى الواجهة، "
        "وتحسن جزئي في بعض المؤشرات، مع استمرار حالة عدم اليقين في المسارات القادمة"
    )
    out = _format_executive_summary(raw)
    assert "\n" in out
    assert len([p for p in out.split("\n") if p.strip()]) >= 2


def test_trace_cache_get_set():
    """التحقق من أن دوال cache الـ trace تعمل (لا تكسر الاستيراد)"""
    from api.routes.ai_summaries import _trace_cache_key, _trace_cache_get, _trace_cache_set

    key = _trace_cache_key("event", "test_id")
    assert key == "trace:event:test_id"
    assert _trace_cache_get("event", "test_id") is None
    _trace_cache_set("event", "test_id", {"object_type": "event", "object_id": "test_id", "documents": []})
    cached = _trace_cache_get("event", "test_id")
    assert cached is not None
    assert cached.get("object_id") == "test_id"
