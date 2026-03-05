"""
اختبارات انحدار AI: مقارنة هيكل المخرجات مع/بدون تفعيل ميزات AI.
Regression tests: compare output structure with AI on vs off.
"""

import pytest


def test_entity_extraction_structure_consistent_with_ai_off(monkeypatch):
    """مع إيقاف AI، المخرجات لها نفس الهيكل (قائمة عناصر مع الحقول المطلوبة)."""
    monkeypatch.setattr("configs.settings.settings.AI_ENTITY_EXTRACTION_USE_AI", False)
    from core.entities.entity_extraction_service import extract_mentions, ExtractedMention

    text = "زار وزير الخارجية السعودي القاهرة والتقى الرئيس المصري."
    out = extract_mentions(text, max_mentions=20)
    assert isinstance(out, list)
    for m in out:
        assert isinstance(m, ExtractedMention)
        assert hasattr(m, "entity_type") and m.entity_type in ("person", "org", "location")
        assert hasattr(m, "canonical_name") and len(m.canonical_name) > 0
        assert hasattr(m, "confidence") and 0 <= m.confidence <= 1.0
    # هيكل ثابت بغض النظر عن AI
    assert all(hasattr(m, "start_offset") and hasattr(m, "end_offset") and hasattr(m, "span_text") for m in out)


def test_entity_extraction_structure_consistent_with_ai_on(monkeypatch):
    """مع تفعيل AI، المخرجات تحافظ على نفس الهيكل (قائمة ExtractedMention بنفس الحقول)."""
    monkeypatch.setattr("configs.settings.settings.AI_ENTITY_EXTRACTION_USE_AI", True)
    from core.entities.entity_extraction_service import extract_mentions, ExtractedMention

    text = "زار وزير الخارجية السعودي القاهرة."
    out = extract_mentions(text, max_mentions=20)
    assert isinstance(out, list)
    for m in out:
        assert isinstance(m, ExtractedMention)
        assert hasattr(m, "entity_type")
        assert hasattr(m, "canonical_name")
        assert hasattr(m, "confidence")
        assert 0 <= m.confidence <= 1.0
    # نفس الحقول المطلوبة كما في المسار الإرشادي
    assert all(hasattr(m, "start_offset") and hasattr(m, "end_offset") and hasattr(m, "span_text") for m in out)


def test_evidence_relevance_score_in_range(monkeypatch):
    """حساب صلة الدليل يعيد قيمة في [0,1] سواء مع AI أو بدونه."""
    from core.events.evidence import EvidenceLinker
    from types import SimpleNamespace

    linker = EvidenceLinker()
    doc = SimpleNamespace(title="أزمة لبنان", content="البنك المركزي أعلن إجراءات.")
    event = SimpleNamespace(title="لبنان", description="أخبار اقتصادية.")

    for use_ai in (False, True):
        monkeypatch.setattr("configs.settings.settings.AI_EVIDENCE_RELEVANCE_USE_AI", use_ai)
        score = linker.calculate_relevance_score(doc, event)
        assert isinstance(score, float), "relevance should be float with AI=%s" % use_ai
        assert 0.0 <= score <= 1.0, "relevance in [0,1] with AI=%s" % use_ai


def test_usage_by_task_structure(monkeypatch):
    """get_usage_by_task يعيد قاموس مهمة -> { total, success, failed }."""
    from core.ai.guard import get_ai_guard

    guard = get_ai_guard()
    by_task = guard.get_usage_by_task(hours=24)
    assert isinstance(by_task, dict)
    for key, val in by_task.items():
        assert isinstance(key, str)
        assert "total" in val and "success" in val and "failed" in val
        assert val["total"] >= 0 and val["success"] >= 0 and val["failed"] >= 0


def test_suggest_event_title_disabled_returns_none(monkeypatch):
    """عند تعطيل AI_EVENT_SUGGEST_TITLE، suggest_event_title_for_document يُرجع None."""
    monkeypatch.setattr("configs.settings.settings.AI_EVENT_SUGGEST_TITLE", False)
    from core.events.linking import suggest_event_title_for_document
    from types import SimpleNamespace

    doc = SimpleNamespace(title="أخبار لبنان", content="البنك المركزي أعلن إجراءات طارئة.")
    out = suggest_event_title_for_document(doc)
    assert out is None


def test_prompt_versions_structure():
    """get_all_versions يعيد قاموس أسماء -> إصدار."""
    from core.ai.prompt_versions import get_all_versions, get_prompt_version

    versions = get_all_versions()
    assert isinstance(versions, dict)
    assert "autopilot" in versions
    assert get_prompt_version("autopilot") == versions["autopilot"]
    assert get_prompt_version("nonexistent") == "unknown"


def test_feature_flags_list_and_override(monkeypatch):
    """قائمة الميزات تحتوي على مفاتيح معروفة؛ التعطيل الديناميكي يعمل."""
    from core.ai.feature_flags import list_ai_feature_flags, set_ai_feature_enabled, get_ai_feature_enabled, clear_ai_feature_override

    flags = list_ai_feature_flags()
    assert "evidence_relevance" in flags
    assert "alert_urgency" in flags
    set_ai_feature_enabled("evidence_relevance", False)
    assert get_ai_feature_enabled("evidence_relevance") is False
    clear_ai_feature_override("evidence_relevance")
    # بعد الإلغاء يعود للاعتماد على الإعدادات
    assert isinstance(get_ai_feature_enabled("evidence_relevance"), bool)


def test_alert_urgency_disabled_returns_none(monkeypatch):
    """عند تعطيل ميزة أولوية التنبيهات، classify_alert_urgency_ai يُرجع None."""
    from core.ai.feature_flags import set_ai_feature_enabled, clear_ai_feature_override
    set_ai_feature_enabled("alert_urgency", False)
    from core.ai.classifiers import classify_alert_urgency_ai
    out = classify_alert_urgency_ai("تنبيه تجريبي", "", "MEDIUM")
    assert out is None
    clear_ai_feature_override("alert_urgency")
