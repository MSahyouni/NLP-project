"""
Migration Script: Add output_preview column to ai_outputs
سكربت ترحيل: إضافة عمود output_preview إلى جدول ai_outputs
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


def migrate() -> bool:
    print("=" * 60)
    print("ترحيل قاعدة البيانات: إضافة output_preview إلى ai_outputs")
    print("=" * 60)
    print()

    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        db_url = str(settings.DATABASE_URL or "").lower()
        is_sqlite = "sqlite" in db_url

        if is_sqlite:
            cols = session.execute(text("PRAGMA table_info(ai_outputs)")).fetchall()
            col_names = {row[1] for row in cols}
            if "output_preview" not in col_names:
                session.execute(text("ALTER TABLE ai_outputs ADD COLUMN output_preview TEXT"))
                session.commit()
                print("✅ تم إضافة العمود: output_preview")
            else:
                print("ℹ️  العمود output_preview موجود بالفعل")
        else:
            # PostgreSQL (and others that support IF NOT EXISTS)
            session.execute(text("ALTER TABLE ai_outputs ADD COLUMN IF NOT EXISTS output_preview TEXT"))
            session.commit()
            print("✅ تم التحقق/إضافة العمود: output_preview")

        print()
        print("✅ تم إكمال الترحيل!")
        return True
    except Exception as e:
        session.rollback()
        print(f"❌ خطأ في الترحيل: {e}")
        import traceback

        traceback.print_exc()
        return False
    finally:
        session.close()


if __name__ == "__main__":
    migrate()

