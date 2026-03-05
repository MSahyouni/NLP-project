"""
Migration: Add Event linking fields (P4)
إضافة primary_document_id + حقول الربط في event_documents + unique index
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import logging
from sqlalchemy import text, inspect
from core.storage.database import get_database_engine, get_session_factory
from configs.settings import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def migrate():
    engine = get_database_engine(settings.DATABASE_URL)
    session_factory = get_session_factory(engine)

    with session_factory() as session:
        try:
            inspector = inspect(engine)

            event_columns = [col['name'] for col in inspector.get_columns('events')]
            if 'primary_document_id' not in event_columns:
                logger.info("➕ Adding primary_document_id to events")
                session.execute(text(
                    "ALTER TABLE events ADD COLUMN primary_document_id VARCHAR"
                ))

            event_doc_columns = [col['name'] for col in inspector.get_columns('event_documents')]
            if 'link_type' not in event_doc_columns:
                logger.info("➕ Adding link_type to event_documents")
                session.execute(text(
                    "ALTER TABLE event_documents ADD COLUMN link_type VARCHAR DEFAULT 'supporting' NOT NULL"
                ))

            if 'created_by' not in event_doc_columns:
                logger.info("➕ Adding created_by to event_documents")
                session.execute(text(
                    "ALTER TABLE event_documents ADD COLUMN created_by VARCHAR"
                ))

            try:
                session.execute(text(
                    "UPDATE event_documents SET link_type='primary' "
                    "WHERE (link_type IS NULL OR link_type='') AND is_primary_evidence=1"
                ))
            except Exception:
                pass

            session.execute(text(
                "CREATE UNIQUE INDEX IF NOT EXISTS uq_event_document ON event_documents (event_id, document_id)"
            ))

            session.commit()
            logger.info("✅ Migration completed successfully")
        except Exception as exc:
            session.rollback()
            logger.error("❌ Migration failed: %s", exc, exc_info=True)
            raise


if __name__ == "__main__":
    migrate()
