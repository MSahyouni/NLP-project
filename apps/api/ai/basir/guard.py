"""
AI Budget & Rate Limiting Guard
نظام حماية AI من التكلفة والضغط الزائد
"""

import logging
import hashlib
import time
from typing import Optional, Dict, Tuple
from datetime import datetime, timedelta
from collections import defaultdict
from sqlalchemy.orm import Session
from sqlalchemy import func

from core.storage.database import (
    get_database_engine,
    get_session_factory,
    AIUsage,
    AIOutput
)
from configs.settings import settings
from core.auth.audit import get_audit_logger

logger = logging.getLogger(__name__)


class AIGuard:
    """حارس AI - إدارة Budget و Rate Limiting"""
    
    def __init__(self):
        """تهيئة AI Guard"""
        self.engine = get_database_engine(settings.DATABASE_URL)
        self.Session = get_session_factory(self.engine)
        self.audit_logger = get_audit_logger()
        
        # إعدادات من Settings (موحدة وواضحة)
        self.global_max_daily = getattr(settings, 'AI_GLOBAL_MAX_DAILY_REQUESTS', 500)
        self.user_max_daily = getattr(settings, 'AI_USER_MAX_DAILY_REQUESTS', 100)
        self.user_max_hourly = getattr(settings, 'AI_USER_MAX_HOURLY_REQUESTS', 20)
        self.task_max_daily = getattr(settings, 'AI_TASK_MAX_DAILY_REQUESTS', 200)  # لكل مهمة
        self.reset_hour = getattr(settings, 'AI_RESET_HOUR', 0)
        self.auto_disable = getattr(settings, 'AI_AUTO_DISABLE', False)
        
        # Backward compatibility (deprecated - use new names)
        if hasattr(settings, 'AI_MAX_DAILY_REQUESTS') and not hasattr(settings, 'AI_GLOBAL_MAX_DAILY_REQUESTS'):
            self.global_max_daily = getattr(settings, 'AI_MAX_DAILY_REQUESTS', 500)
        if hasattr(settings, 'AI_MAX_REQUESTS_PER_HOUR') and not hasattr(settings, 'AI_USER_MAX_HOURLY_REQUESTS'):
            self.user_max_hourly = getattr(settings, 'AI_MAX_REQUESTS_PER_HOUR', 20)
        if hasattr(settings, 'AI_MAX_REQUESTS_PER_DAY') and not hasattr(settings, 'AI_USER_MAX_DAILY_REQUESTS'):
            self.user_max_daily = getattr(settings, 'AI_MAX_REQUESTS_PER_DAY', 100)
        
        # Rate limiting per user (in-memory cache)
        self.user_requests: Dict[str, list] = defaultdict(list)
        self.user_daily_counts: Dict[str, int] = defaultdict(int)
        
        # Spam protection (prevent rapid regeneration)
        self.regeneration_cache: Dict[str, float] = {}  # input_hash -> last_request_time
        self.min_regeneration_interval = 60  # ثانية واحدة على الأقل بين الطلبات المتشابهة
        
        logger.info(
            f"✅ تم تهيئة AI Guard | "
            f"Global Daily: {self.global_max_daily} | "
            f"User Daily: {self.user_max_daily} | "
            f"User Hourly: {self.user_max_hourly} | "
            f"Task Daily: {self.task_max_daily}"
        )
    
    def check_budget(
        self,
        user_id: Optional[str] = None,
        task: str = "unknown"
    ) -> Tuple[bool, Optional[str]]:
        """
        التحقق من Budget و Rate Limits
        
        Args:
            user_id: معرف المستخدم (None = system)
            task: نوع المهمة
        
        Returns:
            (allowed, error_message)
        """
        session = self.Session()
        try:
            now = datetime.now()
            today_start = now.replace(hour=self.reset_hour, minute=0, second=0, microsecond=0)
            if now.hour < self.reset_hour:
                today_start -= timedelta(days=1)
            
            hour_start = now.replace(minute=0, second=0, microsecond=0)
            
            # 1. فحص الحد اليومي العام (Global)
            global_daily_count = session.query(func.count(AIUsage.id)).filter(
                AIUsage.requested_at >= today_start,
                AIUsage.success == True
            ).scalar() or 0
            
            if global_daily_count >= self.global_max_daily:
                if self.auto_disable:
                    logger.warning(f"⚠️  تم تجاوز الحد اليومي العام: {global_daily_count}/{self.global_max_daily}")
                    return False, f"تم تجاوز الحد اليومي العام للـ AI ({self.global_max_daily}). يرجى المحاولة لاحقاً."
                else:
                    logger.warning(f"⚠️  تحذير: تجاوز الحد اليومي العام: {global_daily_count}/{self.global_max_daily}")
            
            # 2. فحص الحد لكل مستخدم (إذا كان user_id موجود)
            if user_id:
                # 2.1 الحد اليومي للمستخدم
                user_daily_count = session.query(func.count(AIUsage.id)).filter(
                    AIUsage.user_id == user_id,
                    AIUsage.requested_at >= today_start,
                    AIUsage.success == True
                ).scalar() or 0
                
                if user_daily_count >= self.user_max_daily:
                    logger.warning(f"⚠️  تم تجاوز حد المستخدم اليومي: {user_id} ({user_daily_count}/{self.user_max_daily})")
                    return False, f"تم تجاوز حدك اليومي للـ AI ({self.user_max_daily}). يرجى المحاولة غداً."
                
                # 2.2 الحد الساعي للمستخدم
                user_hourly_count = session.query(func.count(AIUsage.id)).filter(
                    AIUsage.user_id == user_id,
                    AIUsage.requested_at >= hour_start,
                    AIUsage.success == True
                ).scalar() or 0
                
                if user_hourly_count >= self.user_max_hourly:
                    logger.warning(f"⚠️  تم تجاوز حد المستخدم الساعي: {user_id} ({user_hourly_count}/{self.user_max_hourly})")
                    return False, f"تم تجاوز حدك الساعي للـ AI ({self.user_max_hourly}). يرجى المحاولة بعد ساعة."
            
            # 3. فحص الحد لكل مهمة (Task-specific)
            if task and task != "unknown":
                task_daily_count = session.query(func.count(AIUsage.id)).filter(
                    AIUsage.operation == task,
                    AIUsage.requested_at >= today_start,
                    AIUsage.success == True
                ).scalar() or 0
                
                if task_daily_count >= self.task_max_daily:
                    logger.warning(f"⚠️  تم تجاوز حد المهمة اليومي: {task} ({task_daily_count}/{self.task_max_daily})")
                    return False, f"تم تجاوز حد المهمة '{task}' اليومي ({self.task_max_daily}). يرجى المحاولة لاحقاً."
            
            return True, None
            
        except Exception as e:
            logger.error(f"❌ خطأ في check_budget: {e}")
            # في حالة الخطأ، نسمح بالطلب (fail-open)
            return True, None
        finally:
            session.close()
    
    def check_regeneration_spam(
        self,
        input_hash: str,
        user_id: Optional[str] = None
    ) -> Tuple[bool, Optional[str]]:
        """
        منع إعادة التوليد السريع (Spam Protection)
        
        Args:
            input_hash: Hash للـ input
            user_id: معرف المستخدم
        
        Returns:
            (allowed, error_message)
        """
        now = time.time()
        last_request = self.regeneration_cache.get(input_hash)
        
        if last_request:
            elapsed = now - last_request
            if elapsed < self.min_regeneration_interval:
                remaining = int(self.min_regeneration_interval - elapsed)
                logger.warning(f"⚠️  محاولة إعادة توليد سريعة جداً: {remaining} ثانية متبقية")
                return False, f"يرجى الانتظار {remaining} ثانية قبل إعادة التوليد."
        
        # تحديث Cache
        self.regeneration_cache[input_hash] = now
        
        # تنظيف Cache القديم (أقدم من ساعة)
        cutoff = now - 3600
        self.regeneration_cache = {
            k: v for k, v in self.regeneration_cache.items()
            if v > cutoff
        }
        
        return True, None
    
    def record_usage(
        self,
        user_id: Optional[str],
        endpoint: str,
        operation: str,
        task: Optional[str] = None,
        model: Optional[str] = None,
        provider: Optional[str] = None,
        tokens_used: Optional[int] = None,
        cost: Optional[float] = None,
        execution_time: float = 0.0,
        duration_ms: Optional[int] = None,
        success: bool = True,
        error_type: Optional[str] = None,
        error_message: Optional[str] = None,
        ai_output_id: Optional[str] = None
    ):
        """
        تسجيل استخدام AI (مع تحسينات)
        
        Args:
            user_id: معرف المستخدم
            endpoint: اسم الـ endpoint
            operation: نوع العملية
            task: نوع المهمة (event_summary, alert_explain, etc.)
            model: اسم النموذج المستخدم
            provider: مزود AI (ollama, openai)
            tokens_used: عدد الرموز المستخدمة
            cost: التكلفة المقدرة (USD)
            execution_time: وقت التنفيذ (بالثواني)
            duration_ms: وقت التنفيذ (بالميلي ثانية)
            success: نجاح العملية
            error_type: نوع الخطأ
            error_message: رسالة الخطأ
            ai_output_id: معرف AIOutput المرتبط
        """
        session = self.Session()
        try:
            usage = AIUsage(
                user_id=user_id,
                endpoint=endpoint,
                operation=operation,
                task=task or operation,  # استخدام operation كـ task افتراضي
                model=model,
                provider=provider,
                tokens_used=tokens_used,
                cost=cost,
                execution_time=execution_time,
                duration_ms=duration_ms or int(execution_time * 1000),
                success=success,
                error_type=error_type,
                error_message=error_message,
                ai_output_id=ai_output_id
            )
            session.add(usage)
            session.commit()
            
            # تسجيل Audit Log
            if user_id:
                self.audit_logger.log(
                    user_id=user_id,
                    username=None,
                    action="ai_request",
                    resource_type="ai",
                    resource_id=ai_output_id,
                    details={
                        "endpoint": endpoint,
                        "operation": operation,
                        "task": task,
                        "success": success,
                        "tokens_used": tokens_used,
                        "cost": cost,
                        "duration_ms": duration_ms
                    }
                )
            
        except Exception as e:
            session.rollback()
            logger.error(f"❌ خطأ في record_usage: {e}")
        finally:
            session.close()
    
    def get_usage_stats(
        self,
        user_id: Optional[str] = None,
        hours: int = 24
    ) -> Dict:
        """
        الحصول على إحصائيات الاستخدام
        
        Args:
            user_id: معرف المستخدم (None = جميع المستخدمين)
            hours: عدد الساعات
        
        Returns:
            Dictionary مع الإحصائيات
        """
        session = self.Session()
        try:
            now = datetime.now()
            start_time = now - timedelta(hours=hours)
            
            query = session.query(AIUsage).filter(
                AIUsage.requested_at >= start_time
            )
            
            if user_id:
                query = query.filter(AIUsage.user_id == user_id)
            
            usages = query.all()
            
            total_requests = len(usages)
            successful_requests = sum(1 for u in usages if u.success)
            failed_requests = total_requests - successful_requests
            
            total_tokens = sum(u.tokens_used or 0 for u in usages)
            total_cost = sum(u.cost or 0.0 for u in usages)
            avg_execution_time = sum(u.execution_time for u in usages) / total_requests if total_requests > 0 else 0.0
            
            return {
                "total_requests": total_requests,
                "successful_requests": successful_requests,
                "failed_requests": failed_requests,
                "total_tokens": total_tokens,
                "total_cost": round(total_cost, 4),
                "avg_execution_time": round(avg_execution_time, 2),
                "period_hours": hours
            }
            
        except Exception as e:
            logger.error(f"❌ خطأ في get_usage_stats: {e}")
            return {}
        finally:
            session.close()

    def get_usage_by_task(
        self,
        hours: int = 24,
        user_id: Optional[str] = None
    ) -> Dict[str, Dict[str, int]]:
        """
        إحصائيات الاستخدام حسب المهمة (للمراقبة والتكلفة حسب الميزة).
        
        Returns:
            { "autopilot_propose": {"total": N, "success": M, "failed": K }, ... }
        """
        session = self.Session()
        try:
            now = datetime.now()
            start_time = now - timedelta(hours=hours)
            query = session.query(AIUsage).filter(AIUsage.requested_at >= start_time)
            if user_id:
                query = query.filter(AIUsage.user_id == user_id)
            usages = query.all()
            by_task: Dict[str, Dict[str, int]] = defaultdict(lambda: {"total": 0, "success": 0, "failed": 0})
            for u in usages:
                key = (u.task or u.operation or "unknown")
                by_task[key]["total"] += 1
                if u.success:
                    by_task[key]["success"] += 1
                else:
                    by_task[key]["failed"] += 1
            return dict(by_task)
        except Exception as e:
            logger.error("get_usage_by_task: %s", e)
            return {}
        finally:
            session.close()
    
    def calculate_input_hash(self, input_data: str) -> str:
        """
        حساب Hash للـ input
        
        Args:
            input_data: بيانات الـ input (string)
        
        Returns:
            Hash string
        """
        return hashlib.sha256(input_data.encode('utf-8')).hexdigest()


# Singleton
_ai_guard_instance = None


def get_ai_guard() -> AIGuard:
    """الحصول على AI Guard (Singleton)"""
    global _ai_guard_instance
    if _ai_guard_instance is None:
        _ai_guard_instance = AIGuard()
    return _ai_guard_instance
