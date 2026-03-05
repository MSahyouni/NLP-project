"""
Migration Script: Add AI Outputs Table
سكربت ترحيل: إضافة جدول ai_outputs لتخزين مخرجات AI
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.storage.database import Base, AIOutput
from configs.settings import settings
from core.storage.database import get_database_engine
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def migrate():
    """إضافة جدول ai_outputs"""
    print("=" * 60)
    print("ترحيل قاعدة البيانات: إضافة جدول ai_outputs")
    print("=" * 60)
    print()
    
    try:
        engine = get_database_engine(settings.DATABASE_URL)
        
        # إنشاء جدول AIOutput
        print("📝 إنشاء جدول ai_outputs...")
        AIOutput.__table__.create(engine, checkfirst=True)
        print("✅ تم إنشاء جدول ai_outputs")
        
        print()
        print("✅ تم إكمال الترحيل!")
        print()
        print("الجدول ai_outputs يحتوي على:")
        print("  - id: معرف فريد")
        print("  - object_type: نوع الكائن (event, alert, brief, document)")
        print("  - object_id: معرف الكائن")
        print("  - task: نوع المهمة (event_summary, alert_explain, daily_brief)")
        print("  - model: اسم النموذج المستخدم")
        print("  - provider: مزود AI (ollama, openai)")
        print("  - input_hash: Hash للـ input (للكشف عن التكرار)")
        print("  - output_json: الناتج الكامل (JSON)")
        print("  - confidence: درجة الثقة (0.0 - 1.0)")
        print("  - created_at: وقت الإنشاء")
        print("  - created_by: منشئ السجل (user_id أو 'system')")
        print("  - status: الحالة (active, superseded, failed)")
        
    except Exception as e:
        print(f"❌ خطأ في الترحيل: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    return True


if __name__ == "__main__":
    migrate()
