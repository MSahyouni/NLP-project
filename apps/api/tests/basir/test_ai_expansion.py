"""
Unit tests for AI expansion features (no real API calls).
اختبارات وحدة لتوسعات الذكاء الاصطناعي دون استدعاء API حقيقي.
"""

import pytest


def test_entity_extraction_rule_based_when_ai_disabled(monkeypatch):
    """عند تعطيل AI_ENTITY_EXTRACTION_USE_AI يُستخدم المسار القائم على القواعد."""
    monkeypatch.setattr("configs.settings.settings.AI_ENTITY_EXTRACTION_USE_AI", False)
    from core.entities.entity_extraction_service import extract_mentions, ExtractedMention

    text = "التقى الرئيس بشار الأسد بوزير الخارجية."
    mentions = extract_mentions(text, max_mentions=20)
    assert isinstance(mentions, list)
    for m in mentions:
        assert isinstance(m, ExtractedMention)
        assert m.entity_type in ("person", "org", "location")
        assert len(m.canonical_name) > 0
        assert 0 <= m.confidence <= 1.0


def test_expand_search_query_ai_when_disabled(monkeypatch):
    """عند تعطيل توسيع الاستعلام يُعاد الاستعلام الأصلي فقط."""
    monkeypatch.setattr("configs.settings.settings.AI_SEARCH_QUERY_EXPANSION", False)
    from core.ai.search_utils import expand_search_query_ai

    assert expand_search_query_ai("أزمة سوريا") == ["أزمة سوريا"]
    assert expand_search_query_ai("") == []
    assert expand_search_query_ai("   ") == []


def test_expand_search_query_ai_returns_list():
    """توسيع الاستعلام يُرجع قائمة (حتى عند فشل AI يُرجع [query])."""
    from core.ai.search_utils import expand_search_query_ai

    result = expand_search_query_ai("test query")
    assert isinstance(result, list)
    assert len(result) >= 1
    assert "test query" in result or result[0] == "test query"


def test_embedding_service_disabled_returns_empty(monkeypatch):
    """عند تعطيل التضمينات embed يُرجع [] و is_available False."""
    monkeypatch.setattr("configs.settings.settings.AI_USE_EMBEDDINGS", False)
    from core.ai.embeddings import EmbeddingService

    EmbeddingService._instance = None
    svc = EmbeddingService.get_instance()
    assert svc.embed("any text") == []
    assert svc.is_available() is False
    EmbeddingService._instance = None


def test_embedding_service_cloud_uses_ai_model(monkeypatch):
    """عند استخدام Ollama Cloud يُستخدم AI_MODEL كنموذج تضمينات (لا nomic محلي)."""
    monkeypatch.setattr("configs.settings.settings.AI_PROVIDER", "ollama")
    monkeypatch.setattr("configs.settings.settings.AI_BASE_URL", "https://ollama.com")
    monkeypatch.setattr("configs.settings.settings.AI_EMBEDDING_MODEL", None)
    monkeypatch.setattr("configs.settings.settings.AI_MODEL", "gpt-oss:120b")
    from core.ai.embeddings import EmbeddingService

    EmbeddingService._instance = None
    svc = EmbeddingService.get_instance()
    assert svc._embedding_model == "gpt-oss:120b"
    EmbeddingService._instance = None


def test_cosine_similarity():
    """cosine_similarity يعيد قيمة بين 0 و 1 للنفس المتجه."""
    from core.ai.embeddings import EmbeddingService

    a = [1.0, 0.0, 0.0]
    b = [1.0, 0.0, 0.0]
    assert EmbeddingService.cosine_similarity(a, b) == pytest.approx(1.0)
    c = [0.0, 1.0, 0.0]
    assert EmbeddingService.cosine_similarity(a, c) == pytest.approx(0.0)


def test_search_filter_none_for_empty_search():
    """_search_filter يعيد None عندما search فارغ."""
    from api.routes.documents import _search_filter

    assert _search_filter(None, None, None) is None
    assert _search_filter("", None, None) is None


def test_narrative_evaluate_rule_structure():
    """evaluate_rule يُرجع NarrativeMatch بالحقول المطلوبة."""
    from core.narratives.rule_engine import evaluate_rule, NarrativeMatch
    from types import SimpleNamespace

    rule = SimpleNamespace(
        id="r1",
        name="test",
        rule_json={"keywords": ["سوريا"], "logic": "OR", "keyword_fields": "both"},
    )
    doc = SimpleNamespace(
        id="d1",
        title="أخبار سوريا",
        content="محتوى عن سوريا",
        source="test",
        source_url="",
        published_at=None,
    )
    match = evaluate_rule(rule, doc)
    assert isinstance(match, NarrativeMatch)
    assert match.matched is True
    assert isinstance(match.score, (int, float))
    assert "rule_id" in match.evidence and match.evidence["rule_id"] == "r1"


def test_evidence_relevance_rule_based_when_ai_disabled(monkeypatch):
    """عند تعطيل AI_EVIDENCE_RELEVANCE_USE_AI يُستخدم الحساب الإرشادي فقط."""
    monkeypatch.setattr("configs.settings.settings.AI_EVIDENCE_RELEVANCE_USE_AI", False)
    from core.events.evidence import EvidenceLinker
    from types import SimpleNamespace

    linker = EvidenceLinker()
    doc = SimpleNamespace(
        title="أزمة اقتصادية في لبنان",
        content="البنك المركزي أعلن عن إجراءات طارئة.",
    )
    event = SimpleNamespace(
        title="أزمة لبنان",
        description="أخبار عن لبنان والاقتصاد.",
    )
    score = linker.calculate_relevance_score(doc, event)
    assert isinstance(score, float)
    assert 0.0 <= score <= 1.0


def test_source_intelligence_unknown_domain_tier3_when_ai_disabled(monkeypatch):
    """عند تعطيل AI_SOURCE_INTELLIGENCE_USE_AI المصادر غير المعروفة تُصنّف Tier 3."""
    monkeypatch.setattr("configs.settings.settings.AI_SOURCE_INTELLIGENCE_USE_AI", False)
    from core.ingestion.source_intelligence import get_source_intelligence, SourceTier

    si = get_source_intelligence()
    # مجال غير موجود في القائمة الثابتة
    tier = si.get_tier("https://unknown-blog-xyz123.net/article")
    assert tier == SourceTier.TIER_3
