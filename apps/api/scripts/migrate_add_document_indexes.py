"""
Migration: Add Indexes to Documents Table
إضافة فهارس لتحسين الأداء
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.storage.database import (
    get_database_engine,
    get_session_factory,
    Base,
    Document
)
from sqlalchemy import Index
from configs.settings import settings
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def migrate():
    """إضافة فهارس لجدول documents"""
    engine = get_database_engine(settings.DATABASE_URL)
    
    try:
        logger.info("🔄 بدء Migration: إضافة فهارس لجدول documents...")
        
        # إنشاء الفهارس
        indexes = [
            Index('idx_doc_published_at', Document.published_at),
            Index('idx_doc_collected_at', Document.collected_at),
            Index('idx_doc_source', Document.source),
            Index('idx_doc_source_url', Document.source_url),
            Index('idx_doc_content_hash', Document.content_hash),
            Index('idx_doc_published_source', Document.published_at, Document.source),
        ]
        
        for idx in indexes:
            try:
                idx.create(bind=engine, checkfirst=True)
                logger.info(f"✅ تم إنشاء Index: {idx.name}")
            except Exception as e:
                logger.warning(f"⚠️ فشل إنشاء Index {idx.name}: {e}")
        
        logger.info("✅ تم إضافة الفهارس بنجاح")
        
    except Exception as e:
        logger.error(f"❌ خطأ في Migration: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    migrate()
