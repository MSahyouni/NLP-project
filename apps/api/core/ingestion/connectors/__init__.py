"""
Ingestion Connectors
موصلات جلب البيانات من مصادر مختلفة
"""

from core.ingestion.connectors.rss_connector import RSSConnector, RSSManager
from core.ingestion.connectors.web_scraper import WebScraper
from core.ingestion.connectors.twitter_connector import TwitterConnector, TwitterManager

__all__ = [
    'RSSConnector',
    'RSSManager',
    'WebScraper',
    'TwitterConnector',
    'TwitterManager',
]
