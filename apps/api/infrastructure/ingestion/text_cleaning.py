"""
Text cleaning utilities for news content.

هدفها إزالة boilerplate الشائع من بعض المواقع (RT/Al Jazeera) بدون كسر النص.
"""

from __future__ import annotations

import re
from typing import Optional
from urllib.parse import urlparse


_SPACE_RE = re.compile(r"\s+")


def _norm_space(s: str) -> str:
    return _SPACE_RE.sub(" ", (s or "")).strip()


def domain_from_url(url: str) -> str:
    try:
        return (urlparse(url).netloc or "").lower()
    except Exception:
        return ""


def trim_before_title(text: str, title: Optional[str]) -> str:
    """
    إذا كان النص يحتوي العنوان، قص أي شيء قبله.
    مفيد لإزالة عناصر الهيدر/Stories/Share قبل بداية المقال.
    """
    if not text or not title:
        return text or ""
    try:
        probe = _norm_space(title)[:60]
        idx = text.find(probe)
        if idx > 0:
            return text[idx:]
    except Exception:
        pass
    return text


_RT_PREFIX_RE = re.compile(
    r"^\s*\d+\s*دقيقة\b.*?خلال\s+\d{4}\s+",
    flags=re.IGNORECASE | re.DOTALL,
)


def clean_rt(text: str, title: Optional[str] = None) -> str:
    """
    تنظيف RT Arabic:
    - قص قبل العنوان إن وُجد
    - إزالة مقدمة شائعة تبدأ بـ "90 دقيقة ..." وتنتهي عادةً بـ "خلال 2026"
    """
    if not text:
        return ""
    text = trim_before_title(text, title)

    head = text[:300]
    if "دقيقة" in head and ("فيديوهات" in head or "وول ستريت" in head or "سيناريوهات" in head):
        text = _RT_PREFIX_RE.sub("", text, count=1)

    return _norm_space(text)


def clean_aljazeera(text: str, title: Optional[str] = None) -> str:
    """
    تنظيف Al Jazeera (EN):
    - قص قبل العنوان إن وُجد
    - إزالة "Share Save" المتكررة في بداية/وسط أول سطر
    """
    if not text:
        return ""
    text = trim_before_title(text, title)

    # إزالة Share Save في البداية أو قرب البداية
    if "Share Save" in text[:250]:
        text = re.sub(r"^\s*Share Save\s+", "", text, count=1)
        # أحياناً تظهر داخل السطر بعد جملة قصيرة
        text = text.replace(" Share Save ", " ")

    return _norm_space(text)


_SPUTNIK_NOISE_LINE_RE = re.compile(
    r"(^|\n)\s*(?:\d{2}:\d{2}\s*(?:GMT)?\s*\d+\s*د|(?:\d{2}:\d{2}\s*){6,}|\d{2}:\d{2}\s*GMT\s*\d+\s*د)\s*(?=\n|$)",
    flags=re.IGNORECASE,
)

_SPUTNIK_GARBAGE_RE = re.compile(
    r"(?:صيغة الاتصال|تم إغلاق المناقشة|يمكنك المشاركة في المناقشة|للمشاركة في المناقشة|قم بتسجيل الدخول|loader المحادثات|Заголовок открываемого материала|تم حظر دخولك إلى المحادثة|إذا كنت غير موافق على الحظر|©\s*Fotolia|MIA\s*[«„\"']?Rossiya\s+Segodnya[»“\"']?)",
    flags=re.IGNORECASE,
)


def clean_sputnik_arabic(text: str, title: Optional[str] = None) -> str:
    """
    تنظيف Sputnik Arabic (sarabic.ae / Sputnik عربي):
    - قص قبل العنوان إن وُجد
    - إزالة عناصر واجهة/برامج/أوقات (00:00..23:00) + سطور جدول البث
    - إزالة نصوص "تم إغلاق المناقشة" وحقول تواصل/حظر/garbage
    """
    if not text:
        return ""

    text = trim_before_title(text, title)

    # remove obvious UI garbage / discussion widgets / metadata
    if _SPUTNIK_GARBAGE_RE.search(text):
        text = _SPUTNIK_GARBAGE_RE.sub(" ", text)

    # remove heavy schedule grids and time-slot lines
    text = _SPUTNIK_NOISE_LINE_RE.sub("\n", text)

    # remove "مدار الليل والنهار" program blocks (high precision keywords)
    if "مدار الليل والنهار" in text or "بودكاست" in text or "البرنامج" in text:
        lines = []
        for ln in (text or "").splitlines():
            s = ln.strip()
            if not s:
                continue
            # likely program schedule lines
            if ("مدار الليل والنهار" in s) or ("بودكاست" in s) or ("البرنامج" in s and "الكرملين" not in s):
                continue
            if "GMT" in s and any(ch.isdigit() for ch in s) and ("د" in s or "دقيقة" in s):
                continue
            lines.append(s)
        text = "\n".join(lines)

    return _norm_space(text)

