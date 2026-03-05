"""
Ingestion Module
جلب البيانات من المصادر المفتوحة
"""

from core.ingestion.connectors.rss_connector import RSSConnector, RSSManager
from core.ingestion.connectors.web_scraper import WebScraper
from core.ingestion.connectors.twitter_connector import TwitterConnector, TwitterManager
from core.ingestion.source_manager import SourceManager, SourceType, SourceTag
from core.ingestion.deduplication import DeduplicationEngine

__all__ = [
    # RSS
    'RSSConnector',
    'RSSManager',
    # Web Scraping
    'WebScraper',
    # Twitter
    'TwitterConnector',
    'TwitterManager',
    # Source Management
    'SourceManager',
    'SourceType',
    'SourceTag',
    # Deduplication
    'DeduplicationEngine',
]
