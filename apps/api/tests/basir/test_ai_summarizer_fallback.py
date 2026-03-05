import pytest

from core.ai.services import AISummarizer


def test_summarizer_fallback_on_empty_response(monkeypatch):
    """
    يجب ألا يرمي Exception
    ويجب أن يرجع fallback summary
    """

    class DummyClient:
        def generate(self, *args, **kwargs):
            return ""

    summarizer = AISummarizer(client=DummyClient())

    result = summarizer.summarize("نص تجريبي")

    assert "summary" in result
    assert result["summary"] != ""
    assert result["confidence"] == 0
