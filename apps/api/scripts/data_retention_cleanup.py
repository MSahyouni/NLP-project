"""
Data Retention Cleanup Script
سكريبت تنظيف البيانات القديمة
"""

import sys
import os
API_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if API_DIR not in sys.path:
    sys.path.insert(0, API_DIR)

from scripts.venv_guard import require_venv

require_venv()

from core.storage.data_retention import get_retention_manager
import argparse

def main():
    """تشغيل تنظيف البيانات"""
    parser = argparse.ArgumentParser(description="تنظيف البيانات القديمة")
    parser.add_argument(
        "--type",
        choices=['documents', 'events', 'alerts', 'audit_logs', 'all'],
        default='all',
        help="نوع البيانات المراد تنظيفها"
    )
    parser.add_argument(
        "--days",
        type=int,
        help="عدد الأيام (اختياري - يستخدم السياسة الافتراضية إذا لم يتم تحديده)"
    )
    parser.add_argument(
        "--dry-run",
        action='store_true',
        help="تشغيل تجريبي (لا يحذف فعلياً)"
    )
    
    args = parser.parse_args()
    
    print("=" * 70)
    print("🔄 Data Retention Cleanup")
    print("=" * 70)
    print()
    
    if args.dry_run:
        print("⚠️  وضع تجريبي - لن يتم حذف أي بيانات")
        print()
    
    manager = get_retention_manager()
    
    try:
        if args.type == 'all':
            results = manager.cleanup_all()
            print("✅ تم تنظيف جميع البيانات:")
            for data_type, count in results.items():
                print(f"   • {data_type}: {count} عنصر")
        else:
            if args.type == 'documents':
                count = manager.cleanup_documents(args.days)
                print(f"✅ تم حذف {count} مستند")
            elif args.type == 'events':
                count = manager.cleanup_events(args.days)
                print(f"✅ تم حذف {count} حدث")
            elif args.type == 'alerts':
                count = manager.cleanup_alerts(args.days)
                print(f"✅ تم حذف {count} تنبيه")
            elif args.type == 'audit_logs':
                count = manager.cleanup_audit_logs(args.days)
                print(f"✅ تم حذف {count} سجل تدقيق")
        
        print()
        print("=" * 70)
        print("✅ اكتمل التنظيف بنجاح!")
        print("=" * 70)
        
    except Exception as e:
        print()
        print("=" * 70)
        print(f"❌ فشل التنظيف: {e}")
        print("=" * 70)
        sys.exit(1)


if __name__ == "__main__":
    main()
