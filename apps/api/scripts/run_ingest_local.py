import logging
import os
import sys

API_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if API_DIR not in sys.path:
    sys.path.insert(0, API_DIR)

from scripts.venv_guard import require_venv

require_venv()

from configs.settings import settings
from core.ingestion.unified_manager import UnifiedIngestionManager

# Configure logging to console
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger('run_ingest_local')

if __name__ == '__main__':
    manager = UnifiedIngestionManager()
    rss_urls = settings.RSS_SOURCES
    limit = getattr(settings, 'RSS_LIMIT_PER_SOURCE', 50)
    hours_back = getattr(settings, 'RSS_HOURS_BACK', 168)
    logger.info(f"Starting local ingestion: {len(rss_urls)} RSS feeds, limit_per_feed={limit}, hours_back={hours_back}")
    docs = manager.fetch_all(rss_urls=rss_urls, limit_per_source=limit, hours_back=hours_back)
    logger.info(f"Local ingestion completed. Documents fetched: {len(docs)}")
    # Print a short sample
    for i, d in enumerate(docs[:10], 1):
        print(i, d.id, d.title[:120].replace('\n',' '))
