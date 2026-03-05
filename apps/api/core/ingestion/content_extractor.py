"""
Content Extractor
استخراج النص الرئيسي من صفحات الأخبار (HTML) بطريقة عامة.

الأولوية:
1) trafilatura (إن كانت مثبتة)
2) BeautifulSoup heuristics (article/main + تنظيف العناصر غير المهمة)
"""

from __future__ import annotations

import re
from typing import Optional, Tuple

from urllib.parse import urlparse

from bs4 import BeautifulSoup


_ARABIC_SPACE_RE = re.compile(r"\s+")
_ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\ufeff]")


def _clean_text(text: str) -> str:
    """تنظيف النص من المسافات الزائدة والأحرف غير المرئية"""
    text = _ZERO_WIDTH_RE.sub("", text or "")
    text = _ARABIC_SPACE_RE.sub(" ", text).strip()
    return text


def extract_with_trafilatura(html: str, url: Optional[str] = None) -> Optional[str]:
    """
    استخراج النص باستخدام trafilatura (الأفضل)
    
    Args:
        html: محتوى HTML
        url: رابط الصفحة (اختياري - يساعد trafilatura)
        
    Returns:
        النص المستخرج أو None
    """
    try:
        import trafilatura  # type: ignore

        extracted = trafilatura.extract(
            html,
            url=url,
            include_comments=False,
            include_tables=False,
            favor_recall=True,
        )
        if extracted:
            return _clean_text(extracted)
        return None
    except Exception:
        return None


def _domain_from_url(url: Optional[str]) -> str:
    try:
        if not url:
            return ""
        return (urlparse(url).netloc or "").lower()
    except Exception:
        return ""


def _remove_noise_nodes(soup: BeautifulSoup) -> None:
    # إزالة العناصر غير المهمة
    for tag in soup(["script", "style", "noscript", "svg", "canvas", "iframe", "form"]):
        tag.decompose()

    # إزالة عناصر layout الشائعة (قوائم/إعلانات/مشاركات/تعليقات)
    for tag in soup.select(
        "nav, aside, header, footer, "
        ".nav, .navbar, .menu, .footer, .header, .sidebar, "
        ".ads, .advert, .ad, "
        ".cookie, .cookies, "
        ".share, .sharing, .social, .socials, "
        ".comments, .comment, #comments, "
        ".related, .recommend, .recommended, .more, .more-news"
    ):
        tag.decompose()


def _pick_candidate_container(soup: BeautifulSoup, url: Optional[str] = None):
    """
    اختيار حاوية النص الرئيسية.
    - يحاول أولاً article/main
    - ثم selectors شائعة (خصوصاً RT)
    - ثم أفضل div/section من حيث نص <p>
    """
    candidate = soup.find("article") or soup.find("main")
    if candidate:
        return candidate

    domain = _domain_from_url(url)
    if "rtarabic" in domain or "rt.com" in domain:
        for sel in (
            "[itemprop='articleBody']",
            ".article__text",
            ".article__content",
            ".article__body",
            ".js-mediator-article",
        ):
            hit = soup.select_one(sel)
            if hit:
                return hit

    for sel in (
        "[itemprop='articleBody']",
        ".post-content",
        ".entry-content",
        ".article-content",
        ".article-body",
        ".content-body",
        "#article-body",
        "#content",
    ):
        hit = soup.select_one(sel)
        if hit:
            return hit

    best = None
    best_score = 0
    for div in soup.find_all(["div", "section"]):
        ps = div.find_all("p")
        if not ps:
            continue
        text = " ".join(p.get_text(" ", strip=True) for p in ps)
        score = len(text)
        if score > best_score:
            best = div
            best_score = score
    return best or soup


def extract_with_bs4(html: str, url: Optional[str] = None) -> str:
    """
    استخراج النص باستخدام BeautifulSoup (fallback)
    
    Args:
        html: محتوى HTML
        
    Returns:
        النص المستخرج
    """
    soup = BeautifulSoup(html or "", "html.parser")

    _remove_noise_nodes(soup)
    candidate = _pick_candidate_container(soup, url=url)

    ps = candidate.find_all("p")
    if ps:
        text = "\n".join(p.get_text(" ", strip=True) for p in ps)
    else:
        text = candidate.get_text(" ", strip=True)

    return _clean_text(text)


def extract_main_text(html: str, url: Optional[str] = None) -> Tuple[str, str]:
    """
    استخراج النص الرئيسي من HTML
    
    الأولوية:
    1. trafilatura (إن كانت مثبتة)
    2. BeautifulSoup (fallback)
    
    Args:
        html: محتوى HTML
        url: رابط الصفحة (اختياري)
        
    Returns:
        (text, method) حيث method هو 'trafilatura' أو 'bs4'
    """
    # محاولة trafilatura أولاً
    t = extract_with_trafilatura(html, url=url)
    if t and len(t) >= 80:
        return t, "trafilatura"
    
    # Fallback إلى BeautifulSoup
    return extract_with_bs4(html, url=url), "bs4"
