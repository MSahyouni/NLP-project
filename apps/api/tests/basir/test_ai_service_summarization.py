import pytest

from core.ai.services import AISummarizer


class DummyClientSuccess:
    """Mock client يرجع نتيجة صحيحة"""
    def generate(self, *args, **kwargs):
        return "هذا ملخص استخباراتي مختصر يوضح الحدث بشكل مباشر ودقيق."


class DummyClientFailure:
    """Mock client يفشل دائمًا"""
    def generate(self, *args, **kwargs):
        raise RuntimeError("AI down")


@pytest.fixture
def sample_text():
    return (
        "أفادت التقارير أن مجموعة مسلحة نفذت هجومًا منسقًا "
        "استهدف منشآت حيوية في المنطقة الشمالية مما أدى إلى "
        "تصعيد أمني وتحركات عسكرية عاجلة."
    )


def test_ai_summarization_success(monkeypatch, sample_text):
    """
    ✅ التحقق من:
    - نجاح التلخيص
    - وجود confidence
    - وجود explanation
    - عدم تفعيل fallback
    """

    summarizer = AISummarizer(client=DummyClientSuccess())

    result = summarizer.summarize(
        text=sample_text,
        max_length=120,
        language="ar",
        summary_type="short",
    )

    assert isinstance(result, dict)

    assert result["fallback"] is False
    assert result["summary"]
    assert isinstance(result["confidence"], int)
    assert 0 <= result["confidence"] <= 100
    assert "explanation" in result
    assert "key_words" in result
    assert isinstance(result["execution_time"], float)


def test_ai_summarization_forced_arabic_output(monkeypatch):
    """
    ✅ التحقق من:
    - إمكانية اختلاف لغة الإدخال عن لغة الإخراج
    - إجبار إخراج عربي حتى لو كان النص إنجليزي
    """
    summarizer = AISummarizer(client=DummyClientSuccess())

    english_text = (
        "Donald Trump says Iran is seriously talking with the US and hopes talks will lead to a nuclear deal."
    )

    result = summarizer.summarize(
        text=english_text,
        max_length=120,
        language="en",           # input language hint
        input_language="en",
        output_language="ar",    # force Arabic output
        summary_type="short",
    )

    assert result["fallback"] is False
    assert result["summary"]
    assert result["language"] == "ar"


def test_ai_summarization_fallback(monkeypatch, sample_text):
    """
    ✅ التحقق من:
    - تفعيل fallback عند فشل AI
    - confidence = 0
    """

    summarizer = AISummarizer(client=DummyClientFailure())

    result = summarizer.summarize(
        text=sample_text,
        max_length=50,
        language="ar",
    )

    assert result["fallback"] is True
    assert result["confidence"] == 0
    assert result["summary"].startswith(sample_text[:30])
    assert "فشل" in result["explanation"] or "تلقائي" in result["explanation"]
