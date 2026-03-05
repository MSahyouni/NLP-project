"""
Migration: Add Annotations Table
إضافة جدول الملاحظات البشرية
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.storage.database import (
    get_database_engine,
    get_session_factory,
    Base,
    Annotation
)
from configs.settings import settings
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def migrate():
    """إضافة جدول annotations"""
    engine = get_database_engine(settings.DATABASE_URL)
    
    try:
        logger.info("🔄 بدء Migration: إضافة جدول annotations...")
        
        # إنشاء الجدول
        Annotation.__table__.create(bind=engine, checkfirst=True)
        
        logger.info("✅ تم إنشاء جدول annotations بنجاح")
        
    except Exception as e:
        logger.error(f"❌ خطأ في Migration: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    migrate()
