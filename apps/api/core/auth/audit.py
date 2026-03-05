"""
Audit Log System
نظام سجل التدقيق
"""

import logging
from typing import Optional, Dict, Any
from datetime import datetime
from sqlalchemy.orm import Session
from core.storage.database import get_database_engine, get_session_factory
from core.storage.rbac_models import AuditLog
from configs.settings import settings

logger = logging.getLogger(__name__)


class AuditLogger:
    """مدير سجل التدقيق"""
    
    def __init__(self):
        """تهيئة Audit Logger"""
        self.engine = get_database_engine(settings.DATABASE_URL)
        self.Session = get_session_factory(self.engine)
    
    def log(
        self,
        user_id: Optional[str],
        username: Optional[str],
        action: str,
        resource_type: str,
        resource_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        """
        تسجيل إجراء في سجل التدقيق
        
        Args:
            user_id: معرف المستخدم
            username: اسم المستخدم
            action: الإجراء (read, write, delete, login, logout)
            resource_type: نوع المورد (document, event, source, etc.)
            resource_id: معرف المورد
            ip_address: عنوان IP
            user_agent: User Agent
            details: تفاصيل إضافية
        """
        session = self.Session()
        try:
            import json
            
            audit_entry = AuditLog(
                user_id=user_id,
                username=username,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                ip_address=ip_address,
                user_agent=user_agent,
                details=json.dumps(details) if details else None,
                timestamp=datetime.now()
            )
            
            session.add(audit_entry)
            session.commit()
            
        except Exception as e:
            session.rollback()
            logger.error(f"❌ خطأ في تسجيل Audit Log: {e}")
        finally:
            session.close()
    
    def get_user_activity(
        self,
        user_id: Optional[str] = None,
        username: Optional[str] = None,
        limit: int = 100
    ) -> list:
        """الحصول على نشاط مستخدم"""
        session = self.Session()
        try:
            query = session.query(AuditLog)
            
            if user_id:
                query = query.filter(AuditLog.user_id == user_id)
            elif username:
                query = query.filter(AuditLog.username == username)
            
            logs = query.order_by(AuditLog.timestamp.desc()).limit(limit).all()
            
            return [
                {
                    'id': log.id,
                    'user_id': log.user_id,
                    'username': log.username,
                    'action': log.action,
                    'resource_type': log.resource_type,
                    'resource_id': log.resource_id,
                    'ip_address': log.ip_address,
                    'timestamp': log.timestamp.isoformat(),
                    'details': log.details
                }
                for log in logs
            ]
        except Exception as e:
            logger.error(f"❌ خطأ في جلب نشاط المستخدم: {e}")
            return []
        finally:
            session.close()
    
    def get_resource_activity(
        self,
        resource_type: str,
        resource_id: Optional[str] = None,
        limit: int = 100
    ) -> list:
        """الحصول على نشاط مورد"""
        session = self.Session()
        try:
            query = session.query(AuditLog).filter(AuditLog.resource_type == resource_type)
            
            if resource_id:
                query = query.filter(AuditLog.resource_id == resource_id)
            
            logs = query.order_by(AuditLog.timestamp.desc()).limit(limit).all()
            
            return [
                {
                    'id': log.id,
                    'user_id': log.user_id,
                    'username': log.username,
                    'action': log.action,
                    'resource_type': log.resource_type,
                    'resource_id': log.resource_id,
                    'ip_address': log.ip_address,
                    'timestamp': log.timestamp.isoformat(),
                    'details': log.details
                }
                for log in logs
            ]
        except Exception as e:
            logger.error(f"❌ خطأ في جلب نشاط المورد: {e}")
            return []
        finally:
            session.close()

    def get_logs_export(
        self,
        from_date: Optional[datetime] = None,
        to_date: Optional[datetime] = None,
        resource_type: Optional[str] = None,
        limit: int = 10000
    ) -> list:
        """
        جلب سجلات التدقيق للتصدير حسب الفترة ونوع المورد.
        للاستخدام في واجهة التصدير والامتثال.
        """
        session = self.Session()
        try:
            query = session.query(AuditLog).order_by(AuditLog.timestamp.desc())
            if from_date is not None:
                query = query.filter(AuditLog.timestamp >= from_date)
            if to_date is not None:
                query = query.filter(AuditLog.timestamp <= to_date)
            if resource_type:
                query = query.filter(AuditLog.resource_type == resource_type)
            logs = query.limit(limit).all()
            return [
                {
                    'id': log.id,
                    'user_id': log.user_id,
                    'username': log.username,
                    'action': log.action,
                    'resource_type': log.resource_type,
                    'resource_id': log.resource_id,
                    'ip_address': log.ip_address,
                    'timestamp': log.timestamp.isoformat(),
                    'details': log.details
                }
                for log in logs
            ]
        except Exception as e:
            logger.error(f"❌ خطأ في تصدير سجل التدقيق: {e}")
            return []
        finally:
            session.close()


# Singleton
_audit_logger = None


def get_audit_logger() -> AuditLogger:
    """الحصول على Audit Logger (Singleton)"""
    global _audit_logger
    if _audit_logger is None:
        _audit_logger = AuditLogger()
    return _audit_logger


def log_audit_event(
    user_id: Optional[str],
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
    username: Optional[str] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> None:
    """
    Wrapper بسيط لتسجيل Audit Event.

    يُستخدم للتوافق مع الاستدعاءات القديمة مثل:
    `from core.auth.audit import log_audit_event`
    """
    get_audit_logger().log(
        user_id=user_id,
        username=username,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        ip_address=ip_address,
        user_agent=user_agent,
        details=details,
    )
