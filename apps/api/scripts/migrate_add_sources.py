"""
Migration Script: Add Sources Table
سكربت ترحيل: إضافة جدول Sources
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.storage.database import Base, Source
from configs.settings import settings
from sqlalchemy import create_engine

def migrate():
    """إضافة جدول Sources"""
    print("=" * 60)
    print("ترحيل قاعدة البيانات: إضافة جدول Sources")
    print("=" * 60)
    print()
    
    try:
        engine = create_engine(settings.DATABASE_URL)
        
        # إنشاء جدول Sources
        print("📝 إنشاء جدول Sources...")
        Source.__table__.create(engine, checkfirst=True)
        print("✅ تم إنشاء جدول Sources")
        
        # تحديث جدول Documents (إضافة source_id, content_hash, is_duplicate, duplicate_of)
        print("📝 تحديث جدول Documents...")
        print("⚠️  ملاحظة: قد تحتاج لتشغيل migration يدوي لإضافة الأعمدة الجديدة")
        print("   ALTER TABLE documents ADD COLUMN source_id VARCHAR;")
        print("   ALTER TABLE documents ADD COLUMN content_hash VARCHAR;")
        print("   ALTER TABLE documents ADD COLUMN is_duplicate BOOLEAN DEFAULT FALSE;")
        print("   ALTER TABLE documents ADD COLUMN duplicate_of VARCHAR;")
        
        print()
        print("✅ تم إكمال الترحيل!")
        
    except Exception as e:
        print(f"❌ خطأ في الترحيل: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    migrate()
