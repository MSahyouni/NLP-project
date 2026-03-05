"""
Migration: إضافة حقول جودة الاستخراج إلى جدول documents وإنشاء جدول document_quality_metrics
Migration: Add quality extraction fields to documents table and create document_quality_metrics table
"""

import logging
import sys
from sqlalchemy import text, inspect
from core.storage.database import get_database_engine, get_session_factory
from configs.settings import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def migrate_add_quality_fields():
    """إضافة حقول جودة الاستخراج"""
    engine = get_database_engine(settings.DATABASE_URL)
    session_factory = get_session_factory(engine)
    
    # تحديد نوع قاعدة البيانات
    is_sqlite = 'sqlite' in settings.DATABASE_URL.lower()
    is_postgresql = 'postgresql' in settings.DATABASE_URL.lower()
    
    with session_factory() as session:
        try:
            inspector = inspect(engine)
            existing_columns = [col['name'] for col in inspector.get_columns('documents')]
            
            logger.info("🔍 فحص الجدول documents...")
            
            # 1. إضافة حقول جديدة إلى جدول documents
            columns_to_add = [
                ('quality_score', 'FLOAT', 'NULL'),
                ('extraction_confidence', 'FLOAT', 'NULL'),
                ('source_reliability_score', 'FLOAT', 'NULL'),
                ('last_quality_check', 'DATETIME' if is_sqlite else 'TIMESTAMP', 'NULL'),
                ('quality_flags', 'TEXT' if is_sqlite else 'JSONB', 'NULL'),
            ]
            
            for col_name, col_type, nullable in columns_to_add:
                if col_name not in existing_columns:
                    if is_sqlite:
                        # SQLite
                        if col_type == 'JSONB':
                            col_type = 'TEXT'  # SQLite لا يدعم JSONB
                        session.execute(text(f"ALTER TABLE documents ADD COLUMN {col_name} {col_type} {nullable}"))
                        logger.info(f"✅ تم إضافة العمود {col_name} إلى documents (SQLite)")
                    elif is_postgresql:
                        # PostgreSQL
                        if col_type == 'JSONB':
                            session.execute(text(f"ALTER TABLE documents ADD COLUMN {col_name} {col_type} {nullable}"))
                        else:
                            session.execute(text(f"ALTER TABLE documents ADD COLUMN {col_name} {col_type} {nullable}"))
                        logger.info(f"✅ تم إضافة العمود {col_name} إلى documents (PostgreSQL)")
                else:
                    logger.info(f"⏭️  العمود {col_name} موجود بالفعل")
            
            # 2. إنشاء جدول document_quality_metrics
            logger.info("🔍 فحص جدول document_quality_metrics...")
            existing_tables = inspector.get_table_names()
            
            if 'document_quality_metrics' not in existing_tables:
                if is_sqlite:
                    # SQLite
                    session.execute(text("""
                        CREATE TABLE IF NOT EXISTS document_quality_metrics (
                            id TEXT PRIMARY KEY,
                            document_id TEXT NOT NULL,
                            quality_score REAL NOT NULL,
                            quality_flags TEXT,
                            quality_reasons TEXT,
                            extraction_method TEXT,
                            extraction_success INTEGER NOT NULL DEFAULT 1,
                            extraction_errors TEXT,
                            content_length INTEGER,
                            title_length INTEGER,
                            detected_language TEXT,
                            language_confidence REAL,
                            source_trust_score REAL,
                            source_category TEXT,
                            improvement_suggestions TEXT,
                            rejected_reason TEXT,
                            checked_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                            checked_by TEXT,
                            FOREIGN KEY (document_id) REFERENCES documents(id)
                        )
                    """))
                    
                    # إنشاء الفهارس
                    session.execute(text("CREATE INDEX IF NOT EXISTS idx_doc_quality_doc ON document_quality_metrics(document_id)"))
                    session.execute(text("CREATE INDEX IF NOT EXISTS idx_doc_quality_score ON document_quality_metrics(quality_score)"))
                    session.execute(text("CREATE INDEX IF NOT EXISTS idx_doc_quality_checked ON document_quality_metrics(checked_at)"))
                    session.execute(text("CREATE INDEX IF NOT EXISTS idx_doc_quality_extraction ON document_quality_metrics(extraction_method)"))
                    
                elif is_postgresql:
                    # PostgreSQL
                    session.execute(text("""
                        CREATE TABLE IF NOT EXISTS document_quality_metrics (
                            id TEXT PRIMARY KEY,
                            document_id TEXT NOT NULL,
                            quality_score REAL NOT NULL,
                            quality_flags JSONB,
                            quality_reasons JSONB,
                            extraction_method TEXT,
                            extraction_success BOOLEAN NOT NULL DEFAULT TRUE,
                            extraction_errors JSONB,
                            content_length INTEGER,
                            title_length INTEGER,
                            detected_language TEXT,
                            language_confidence REAL,
                            source_trust_score REAL,
                            source_category TEXT,
                            improvement_suggestions JSONB,
                            rejected_reason TEXT,
                            checked_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                            checked_by TEXT,
                            FOREIGN KEY (document_id) REFERENCES documents(id)
                        )
                    """))
                    
                    # إنشاء الفهارس
                    session.execute(text("CREATE INDEX IF NOT EXISTS idx_doc_quality_doc ON document_quality_metrics(document_id)"))
                    session.execute(text("CREATE INDEX IF NOT EXISTS idx_doc_quality_score ON document_quality_metrics(quality_score)"))
                    session.execute(text("CREATE INDEX IF NOT EXISTS idx_doc_quality_checked ON document_quality_metrics(checked_at)"))
                    session.execute(text("CREATE INDEX IF NOT EXISTS idx_doc_quality_extraction ON document_quality_metrics(extraction_method)"))
                
                logger.info("✅ تم إنشاء جدول document_quality_metrics")
            else:
                logger.info("⏭️  جدول document_quality_metrics موجود بالفعل")
            
            session.commit()
            logger.info("✅ تم تطبيق Migration بنجاح!")
            
        except Exception as e:
            session.rollback()
            logger.error(f"❌ خطأ في Migration: {e}", exc_info=True)
            raise


if __name__ == "__main__":
    try:
        migrate_add_quality_fields()
        print("\n" + "=" * 60)
        print("✅ Migration completed successfully!")
        print("=" * 60)
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Migration failed: {e}")
        sys.exit(1)
