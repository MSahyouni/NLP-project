"""
PostgreSQL Setup Script
سكربت إعداد PostgreSQL للإنتاج
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine, text
from configs.settings import settings


def setup_postgresql():
    """إعداد PostgreSQL"""
    print("=" * 60)
    print("🚀 إعداد PostgreSQL - Basir-OSINT")
    print("=" * 60)
    print()
    
    # التحقق من DATABASE_URL
    if not settings.DATABASE_URL.startswith("postgresql"):
        print("⚠️  DATABASE_URL لا يشير إلى PostgreSQL")
        print(f"   القيمة الحالية: {settings.DATABASE_URL}")
        print()
        print("يرجى تعديل configs/settings.py أو ملف .env:")
        print('   DATABASE_URL="postgresql://user:password@localhost:5432/basir_db"')
        print()
        return False
    
    try:
        # الاتصال بقاعدة البيانات الافتراضية لإنشاء قاعدة البيانات
        # استخراج معلومات الاتصال
        db_url = settings.DATABASE_URL
        if "/" in db_url:
            parts = db_url.split("/")
            base_url = "/".join(parts[:-1]) + "/postgres"
        else:
            base_url = db_url.replace("/basir_db", "/postgres")
        
        print(f"📡 الاتصال بـ PostgreSQL...")
        print(f"   URL: {base_url.replace('postgresql://', 'postgresql://[مخفي]@')}")
        
        engine = create_engine(base_url, isolation_level="AUTOCOMMIT")
        
        with engine.connect() as conn:
            # التحقق من وجود قاعدة البيانات
            db_name = db_url.split("/")[-1] if "/" in db_url else "basir_db"
            
            result = conn.execute(
                text(f"SELECT 1 FROM pg_database WHERE datname = '{db_name}'")
            )
            exists = result.fetchone()
            
            if not exists:
                print(f"📝 إنشاء قاعدة البيانات '{db_name}'...")
                conn.execute(text(f"CREATE DATABASE {db_name}"))
                print(f"✅ تم إنشاء قاعدة البيانات '{db_name}'")
            else:
                print(f"ℹ️  قاعدة البيانات '{db_name}' موجودة بالفعل")
        
        # تهيئة الجداول
        print()
        print("📋 تهيئة الجداول...")
        from core.storage.database import get_database_engine, init_database
        
        db_engine = get_database_engine(settings.DATABASE_URL)
        init_database(db_engine)
        print("✅ تم تهيئة الجداول")
        
        # تهيئة الفئات
        print()
        print("📂 تهيئة الفئات...")
        from scripts.init_categories import init_categories
        init_categories()
        print("✅ تم تهيئة الفئات")
        
        print()
        print("=" * 60)
        print("✅ اكتمل إعداد PostgreSQL بنجاح!")
        print("=" * 60)
        return True
        
    except Exception as e:
        print()
        print("❌ خطأ في الإعداد:")
        print(f"   {e}")
        print()
        print("🔧 نصائح لحل المشكلة:")
        print("   1. تأكد من تثبيت PostgreSQL")
        print("   2. تأكد من تشغيل خدمة PostgreSQL")
        print("   3. تحقق من معلومات الاتصال (اسم المستخدم، كلمة المرور)")
        print("   4. تأكد من أن المستخدم لديه صلاحيات إنشاء قواعد البيانات")
        print()
        return False


if __name__ == "__main__":
    try:
        success = setup_postgresql()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\n⚠️  تم إلغاء العملية")
        sys.exit(1)

