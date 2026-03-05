"""
Migration Script: Enhance EventDocument table
سكريبت Migration: تحسين جدول event_documents
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import text
from core.storage.database import get_database_engine, get_session_factory
from configs.settings import settings
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def migrate_enhance_event_document():
    """تحسين جدول event_documents"""
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    
    try:
        db_url = settings.DATABASE_URL
        is_sqlite = 'sqlite' in db_url.lower()
        
        logger.info("🔄 بدء Migration لتحسين event_documents...")
        
        # إضافة الأعمدة الجديدة
        new_columns = [
            ('temporal_score', 'REAL', None),
            ('source_trust_score', 'REAL', None),
            ('entity_match_score', 'REAL', None),
            ('overall_score', 'REAL', None),
            ('is_primary_evidence', 'INTEGER', '0'),
            ('evidence_type', 'TEXT', "'AUTO'"),
            ('updated_at', 'TEXT', None),
            ('meta_data', 'TEXT', "'{}'")
        ]
        
        if is_sqlite:
            # SQLite
            result = session.execute(text("PRAGMA table_info(event_documents)"))
            columns = [row[1] for row in result]
            
            for column_name, column_type, default_value in new_columns:
                if column_name not in columns:
                    logger.info(f"⚠️  عمود {column_name} غير موجود - سيتم إضافته...")
                    default_sql = f"DEFAULT {default_value}" if default_value else ""
                    alter_sql = f"ALTER TABLE event_documents ADD COLUMN {column_name} {column_type} {default_sql}"
                    session.execute(text(alter_sql))
                    session.commit()
                    logger.info(f"✅ تم إضافة العمود: {column_name}")
                else:
                    logger.info(f"⏭️  العمود موجود بالفعل: {column_name}")
        else:
            # PostgreSQL
            for column_name, column_type, default_value in new_columns:
                try:
                    result = session.execute(text(
                        f"""
                        SELECT column_name 
                        FROM information_schema.columns 
                        WHERE table_name='event_documents' AND column_name='{column_name}'
                        """
                    ))
                    
                    if not result.fetchone():
                        default_sql = f"DEFAULT {default_value}" if default_value else ""
                        alter_sql = f"ALTER TABLE event_documents ADD COLUMN {column_name} {column_type} {default_sql}"
                        session.execute(text(alter_sql))
                        session.commit()
                        logger.info(f"✅ تم إضافة العمود: {column_name}")
                    else:
                        logger.info(f"⏭️  العمود موجود بالفعل: {column_name}")
                except Exception as e:
                    logger.error(f"❌ خطأ في إضافة العمود {column_name}: {e}")
        
        # تحديث القيم الموجودة
        logger.info("🔄 تحديث القيم الموجودة...")
        from core.storage.database import EventDocument
        event_docs = session.query(EventDocument).all()
        
        updated_count = 0
        for ed in event_docs:
            updated = False
            
            # تحديث overall_score إذا كان None
            if ed.overall_score is None and ed.relevance_score is not None:
                ed.overall_score = ed.relevance_score
                updated = True
            
            # تحديث evidence_type إذا كان None
            if not hasattr(ed, 'evidence_type') or ed.evidence_type is None:
                ed.evidence_type = 'AUTO'
                updated = True
            
            # تحديث is_primary_evidence
            if not hasattr(ed, 'is_primary_evidence'):
                ed.is_primary_evidence = False
                updated = True
            
            if updated:
                updated_count += 1
        
        session.commit()
        logger.info(f"✅ تم تحديث {updated_count} سجل")
        
    except Exception as e:
        logger.error(f"❌ خطأ في Migration: {e}")
        session.rollback()
        raise
    finally:
        session.close()


def main():
    """تشغيل Migration"""
    print("=" * 70)
    print("🔄 Migration Script - Enhance EventDocument table")
    print("=" * 70)
    print()
    
    try:
        migrate_enhance_event_document()
        
        print()
        print("=" * 70)
        print("✅ اكتمل Migration بنجاح!")
        print("=" * 70)
        
    except Exception as e:
        print()
        print("=" * 70)
        print(f"❌ فشل Migration: {e}")
        print("=" * 70)
        sys.exit(1)


if __name__ == "__main__":
    main()
