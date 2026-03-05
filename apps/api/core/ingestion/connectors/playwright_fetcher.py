"""
Playwright fetcher helper (optional dependency)
This module provides a thin wrapper to fetch a page's HTML using Playwright.
If Playwright is not installed, the function returns None and logs a message.
"""
import logging
from typing import Optional

logger = logging.getLogger(__name__)


def fetch_article_with_playwright(url: str, timeout: int = 20) -> Optional[str]:
    """
    Fetch page HTML using Playwright (sync API).

    Args:
        url: Article URL
        timeout: navigation timeout in seconds

    Returns:
        HTML content string on success, or None on failure / if Playwright missing.
    """
    try:
        # Import inside function to avoid hard dependency at module import time
        from playwright.sync_api import sync_playwright
    except Exception as e:
        logger.warning(f"Playwright not available or failed to import: {e}")
        return None

    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            context = browser.new_context(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
            page = context.new_page()
            page.goto(url, timeout=timeout * 1000)
            # wait for network idle briefly
            try:
                page.wait_for_load_state('networkidle', timeout=5000)
            except Exception:
                pass
            content = page.content()
            try:
                page.close()
            except Exception:
                pass
            try:
                context.close()
            except Exception:
                pass
            try:
                browser.close()
            except Exception:
                pass
            return content
    except Exception as e:
        logger.warning(f"Playwright fetch failed for {url}: {e}")
        return None
