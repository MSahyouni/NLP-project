"""
Retroactive cleanup for stored documents content.

What it does:
- Cleans RT Arabic boilerplate ("90 دقيقة ...") and trims before title
- Cleans Al Jazeera boilerplate ("Share Save ...") and trims before title
- Detects "binary/garbled" content and attempts to repair by refetching HTML and extracting main text
- Optionally forces full-text extraction for Sky News (and RT/Al Jazeera) from source_url

Usage:
    Windows: .venv\Scripts\python apps/api/scripts/retro_cleanup_documents.py --limit 500
    Linux/macOS: .venv/bin/python apps/api/scripts/retro_cleanup_documents.py --limit 2000 --force-fulltext
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from typing import Optional

import requests

# Ensure project root is importable when running as a script
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

API_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if API_DIR not in sys.path:
    sys.path.insert(0, API_DIR)

from scripts.venv_guard import require_venv

require_venv()

from configs.settings import settings
from core.ingestion.content_extractor import extract_main_text
from core.ingestion.text_cleaning import domain_from_url, clean_rt, clean_aljazeera, clean_sputnik_arabic, trim_before_title
from core.storage.database import get_database_engine, get_session_factory, Document


logger = logging.getLogger(__name__)


def looks_like_binary_text(text: str) -> bool:
    if not text:
        return False
    n = len(text)
    bad = 0
    for ch in text:
        o = ord(ch)
        if o == 0xFFFD:
            bad += 1
        elif o < 32 and ch not in ("\n", "\r", "\t"):
            bad += 1
    return bad >= 500 or (bad / max(1, n)) >= 0.02


def needs_boilerplate_cleanup(domain: str, text: str) -> bool:
    if not text:
        return False
    head = text[:300]
    if ("rtarabic" in domain or "rt.com" in domain) and ("دقيقة" in head and ("فيديوهات" in head or "سيناريوهات" in head or "وول ستريت" in head)):
        return True
    if "aljazeera" in domain and ("Share Save" in head):
        return True
    if ("sarabic.ae" in domain or "sputniknews" in domain) and (
        ("تم إغلاق المناقشة" in head) or ("صيغة الاتصال" in head) or ("مدار الليل والنهار" in text[:800])
    ):
        return True
    return False

def fetch_and_extract(url: str, title: Optional[str]) -> Optional[str]:
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "ar,en-US;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
        }
        r = requests.get(url, headers=headers, timeout=25, allow_redirects=True)
        if r.status_code != 200 or not r.text:
            return None
        extracted, _method = extract_main_text(r.text, url=url)
        if not extracted or looks_like_binary_text(extracted) or len(extracted) < 200:
            return None
        extracted = trim_before_title(extracted, title)
        dom = domain_from_url(url)
        if "rtarabic" in dom or "rt.com" in dom:
            extracted = clean_rt(extracted, title=title)
        elif "aljazeera" in dom:
            extracted = clean_aljazeera(extracted, title=title)
        elif "sarabic.ae" in dom or "sputniknews" in dom:
            extracted = clean_sputnik_arabic(extracted, title=title)
        return extracted
    except Exception:
        return None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=500)
    parser.add_argument("--force-fulltext", action="store_true", help="Force fetching HTML and replacing content when possible")
    parser.add_argument("--commit-batch", type=int, default=50)
    args = parser.parse_args()

    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()

    updated = 0
    scanned = 0
    repaired = 0
    try:
        docs = (
            session.query(Document)
            .order_by(Document.collected_at.desc())
            .limit(args.limit)
            .all()
        )

        for doc in docs:
            scanned += 1
            title = doc.title or ""
            url = doc.source_url or ""
            dom = domain_from_url(url) if url else ""

            content = doc.content or ""
            original = content

            # 1) If binary/garbled -> try repair from HTML
            if looks_like_binary_text(content):
                fixed = fetch_and_extract(url, title) if url else None
                if fixed:
                    content = fixed
                    repaired += 1

            # 2) Boilerplate cleanup (RT/Al Jazeera)
            if content and doc.title:
                content = trim_before_title(content, title)
            if content and needs_boilerplate_cleanup(dom, content):
                if "rtarabic" in dom or "rt.com" in dom:
                    content = clean_rt(content, title=title)
                elif "aljazeera" in dom:
                    content = clean_aljazeera(content, title=title)
                elif "sarabic.ae" in dom or "sputniknews" in dom:
                    content = clean_sputnik_arabic(content, title=title)

            # 3) Force full-text for certain domains if requested
            if args.force_fulltext and url and dom:
                if ("skynewsarabia.com" in dom) or ("rtarabic" in dom or "rt.com" in dom) or ("aljazeera" in dom) or ("sarabic.ae" in dom) or ("sputniknews" in dom):
                    fixed = fetch_and_extract(url, title)
                    if fixed and len(fixed) > len(content) + 150:
                        content = fixed
                        repaired += 1

            # apply
            if content and content != original:
                doc.content = content
                if isinstance(doc.meta_data, dict):
                    doc.meta_data["retro_cleanup"] = True
                elif doc.meta_data is None:
                    doc.meta_data = {"retro_cleanup": True}
                updated += 1

            if updated and (updated % args.commit_batch == 0):
                session.commit()

        session.commit()
        print(f"scanned={scanned} updated={updated} repaired={repaired}")
        return 0
    finally:
        session.close()


if __name__ == "__main__":
    raise SystemExit(main())

