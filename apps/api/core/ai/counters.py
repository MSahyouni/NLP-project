"""
AI Usage Counters - Atomic counters لتجنب Race Conditions
Atomic counters to prevent race conditions in usage tracking
"""

import logging
from typing import Optional, Dict
from datetime import datetime, timedelta
from sqlalchemy import text
from sqlalchemy.orm import Session

from core.storage.database import get_database_engine, get_session_factory
from configs.settings import settings

logger = logging.getLogger(__name__)


class AICounters:
    """عدادات ذرية لاستخدام AI (Atomic Counters)"""
    
    def __init__(self):
        """تهيئة Atomic Counters"""
        self.engine = get_database_engine(settings.DATABASE_URL)
        self.Session = get_session_factory(self.engine)
    
    def increment_global_daily(self, session: Session, date_key: str) -> int:
        """
        زيادة العداد اليومي العام (ذري)
        
        Args:
            session: DB session
            date_key: مفتاح التاريخ (YYYY-MM-DD)
        
        Returns:
            القيمة الجديدة للعداد
        """
        try:
            # استخدام INSERT ... ON CONFLICT (PostgreSQL) أو UPSERT (SQLite)
            db_url = settings.DATABASE_URL
            is_sqlite = 'sqlite' in db_url.lower()
            
            if is_sqlite:
                # SQLite: INSERT OR IGNORE ثم UPDATE
                session.execute(text(
                    """
                    INSERT OR IGNORE INTO ai_usage_counters (counter_key, counter_value, updated_at)
                    VALUES (:key, 0, :now)
                    """
                ), {"key": f"global_daily:{date_key}", "now": datetime.now()})
                
                session.execute(text(
                    """
                    UPDATE ai_usage_counters
                    SET counter_value = counter_value + 1, updated_at = :now
                    WHERE counter_key = :key
                    """
                ), {"key": f"global_daily:{date_key}", "now": datetime.now()})
            else:
                # PostgreSQL: ON CONFLICT
                session.execute(text(
                    """
                    INSERT INTO ai_usage_counters (counter_key, counter_value, updated_at)
                    VALUES (:key, 1, :now)
                    ON CONFLICT (counter_key) 
                    DO UPDATE SET counter_value = ai_usage_counters.counter_value + 1, updated_at = :now
                    """
                ), {"key": f"global_daily:{date_key}", "now": datetime.now()})
            
            # جلب القيمة الجديدة
            result = session.execute(text(
                "SELECT counter_value FROM ai_usage_counters WHERE counter_key = :key"
            ), {"key": f"global_daily:{date_key}"}).fetchone()
            
            return result[0] if result else 0
            
        except Exception as e:
            logger.error(f"❌ خطأ في increment_global_daily: {e}")
            # Fallback: استخدام COUNT (أبطأ لكن يعمل)
            return self._fallback_count_global_daily(session, date_key)
    
    def increment_user_daily(self, session: Session, user_id: str, date_key: str) -> int:
        """زيادة العداد اليومي للمستخدم (ذري)"""
        try:
            db_url = settings.DATABASE_URL
            is_sqlite = 'sqlite' in db_url.lower()
            
            counter_key = f"user_daily:{user_id}:{date_key}"
            
            if is_sqlite:
                session.execute(text(
                    """
                    INSERT OR IGNORE INTO ai_usage_counters (counter_key, counter_value, updated_at)
                    VALUES (:key, 0, :now)
                    """
                ), {"key": counter_key, "now": datetime.now()})
                
                session.execute(text(
                    """
                    UPDATE ai_usage_counters
                    SET counter_value = counter_value + 1, updated_at = :now
                    WHERE counter_key = :key
                    """
                ), {"key": counter_key, "now": datetime.now()})
            else:
                session.execute(text(
                    """
                    INSERT INTO ai_usage_counters (counter_key, counter_value, updated_at)
                    VALUES (:key, 1, :now)
                    ON CONFLICT (counter_key) 
                    DO UPDATE SET counter_value = ai_usage_counters.counter_value + 1, updated_at = :now
                    """
                ), {"key": counter_key, "now": datetime.now()})
            
            result = session.execute(text(
                "SELECT counter_value FROM ai_usage_counters WHERE counter_key = :key"
            ), {"key": counter_key}).fetchone()
            
            return result[0] if result else 0
            
        except Exception as e:
            logger.error(f"❌ خطأ في increment_user_daily: {e}")
            return self._fallback_count_user_daily(session, user_id, date_key)
    
    def get_counter(self, session: Session, counter_key: str) -> int:
        """الحصول على قيمة عداد"""
        try:
            result = session.execute(text(
                "SELECT counter_value FROM ai_usage_counters WHERE counter_key = :key"
            ), {"key": counter_key}).fetchone()
            return result[0] if result else 0
        except Exception as e:
            logger.error(f"❌ خطأ في get_counter: {e}")
            return 0
    
    def _fallback_count_global_daily(self, session: Session, date_key: str) -> int:
        """Fallback: استخدام COUNT (أبطأ)"""
        from core.storage.database import AIUsage
        from sqlalchemy import func
        
        date_obj = datetime.strptime(date_key, "%Y-%m-%d")
        next_day = date_obj + timedelta(days=1)
        
        count = session.query(func.count(AIUsage.id)).filter(
            AIUsage.requested_at >= date_obj,
            AIUsage.requested_at < next_day,
            AIUsage.success == True
        ).scalar() or 0
        
        return count
    
    def _fallback_count_user_daily(self, session: Session, user_id: str, date_key: str) -> int:
        """Fallback: استخدام COUNT للمستخدم"""
        from core.storage.database import AIUsage
        from sqlalchemy import func
        
        date_obj = datetime.strptime(date_key, "%Y-%m-%d")
        next_day = date_obj + timedelta(days=1)
        
        count = session.query(func.count(AIUsage.id)).filter(
            AIUsage.user_id == user_id,
            AIUsage.requested_at >= date_obj,
            AIUsage.requested_at < next_day,
            AIUsage.success == True
        ).scalar() or 0
        
        return count


# Singleton
_ai_counters_instance = None


def get_ai_counters() -> AICounters:
    """الحصول على AI Counters (Singleton)"""
    global _ai_counters_instance
    if _ai_counters_instance is None:
        _ai_counters_instance = AICounters()
    return _ai_counters_instance
