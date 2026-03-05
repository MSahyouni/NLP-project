from core.narratives.rule_engine import _parse_relevance_from_text


def test_semantic_score_fallback_parses_percent():
    score = _parse_relevance_from_text("درجة الصلة: 85%")
    assert score is not None
    assert abs(score - 0.85) < 1e-9


def test_semantic_score_fallback_parses_numeric_text():
    score = _parse_relevance_from_text("relevance is approximately 0.72 for this narrative")
    assert score is not None
    assert abs(score - 0.72) < 1e-9


def test_semantic_score_fallback_handles_plain_integer():
    score = _parse_relevance_from_text("78")
    assert score is not None
    assert abs(score - 0.78) < 1e-9
