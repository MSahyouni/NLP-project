"""
Data Retention Policy
سياسة الاحتفاظ بالبيانات
"""

import logging
from typing import Optional
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from core.storage.database import get_database_engine, get_session_factory, Document, Event, EventDocument, Alert
from core.storage.rbac_models import AuditLog
from configs.settings import settings

logger = logging.getLogger(__name__)


class DataRetentionManager:
    """مدير سياسة الاحتفاظ بالبيانات"""
    
    def __init__(self):
        """تهيئة Data Retention Manager"""
        self.engine = get_database_engine(settings.DATABASE_URL)
        self.Session = get_session_factory(self.engine)
        
        # سياسات الاحتفاظ (بالأيام)
        self.retention_policies = {
            'documents': {
                'default': 365,  # سنة واحدة
                'classified': 730,  # سنتان للمستندات المصنفة
                'important': None,  # لا حذف للمستندات المهمة
            },
            'events': {
                'default': 730,  # سنتان
                'resolved': 365,  # سنة للأحداث المحلولة
                'active': None,  # لا حذف للأحداث النشطة
            },
            'alerts': {
                'default': 180,  # 6 أشهر
                'acknowledged': 90,  # 3 أشهر للتنبيهات المعترف بها
            },
            'audit_logs': {
                'default': 90,  # 3 أشهر
                'admin_actions': 365,  # سنة للإجراءات الإدارية
            }
        }
    
    def cleanup_documents(self, days: Optional[int] = None) -> int:
        """
        تنظيف المستندات القديمة
        
        Args:
            days: عدد الأيام (إذا None، يستخدم السياسة الافتراضية)
            
        Returns:
            عدد المستندات المحذوفة
        """
        session = self.Session()
        try:
            retention_days = days or self.retention_policies['documents']['default']
            if retention_days is None:
                return 0
            
            cutoff_date = datetime.now() - timedelta(days=retention_days)
            # استثناء المستندات المهمة (متوافق SQLite و PostgreSQL)
            rows = session.query(Document.id, Document.meta_data).filter(
                Document.collected_at < cutoff_date
            ).all()
            def _is_important(m):
                m = m or {}
                return m.get("important") is True or str(m.get("important", "")).lower() == "true"
            to_delete_ids = [doc_id for doc_id, meta in rows if not _is_important(meta)]

            # استثناء مستندات هي دليل رئيسي لأحداث غير محلولة (نشطة)
            active_primary_doc_ids = set(
                session.query(Event.primary_document_id).filter(
                    Event.primary_document_id.isnot(None),
                    Event.status.notin_(("resolved", "archived")),
                ).distinct().all()
            )
            active_primary_doc_ids = {x[0] for x in active_primary_doc_ids if x and x[0]}
            to_delete = [doc_id for doc_id in to_delete_ids if doc_id not in active_primary_doc_ids]
            if to_delete:
                session.query(Document).filter(Document.id.in_(to_delete)).delete(synchronize_session=False)
            deleted = len(to_delete)
            session.commit()
            logger.info(f"✅ تم حذف {deleted} مستند قديم")
            return deleted
            
        except Exception as e:
            session.rollback()
            logger.error(f"❌ خطأ في تنظيف المستندات: {e}")
            return 0
        finally:
            session.close()
    
    def cleanup_events(self, days: Optional[int] = None) -> int:
        """تنظيف الأحداث القديمة"""
        session = self.Session()
        try:
            retention_days = days or self.retention_policies['events']['default']
            if retention_days is None:
                return 0
            
            cutoff_date = datetime.now() - timedelta(days=retention_days)
            
            # حذف الأحداث المحلولة القديمة فقط
            deleted = session.query(Event).filter(
                Event.status == 'resolved',
                Event.last_updated < cutoff_date
            ).delete(synchronize_session=False)
            
            session.commit()
            logger.info(f"✅ تم حذف {deleted} حدث قديم")
            return deleted
            
        except Exception as e:
            session.rollback()
            logger.error(f"❌ خطأ في تنظيف الأحداث: {e}")
            return 0
        finally:
            session.close()
    
    def cleanup_alerts(self, days: Optional[int] = None) -> int:
        """تنظيف التنبيهات القديمة"""
        session = self.Session()
        try:
            retention_days = days or self.retention_policies['alerts']['default']
            if retention_days is None:
                return 0
            
            cutoff_date = datetime.now() - timedelta(days=retention_days)
            
            # حذف التنبيهات القديمة المعترف بها
            deleted = session.query(Alert).filter(
                Alert.acknowledged == True,
                Alert.created_at < cutoff_date
            ).delete(synchronize_session=False)
            
            session.commit()
            logger.info(f"✅ تم حذف {deleted} تنبيه قديم")
            return deleted
            
        except Exception as e:
            session.rollback()
            logger.error(f"❌ خطأ في تنظيف التنبيهات: {e}")
            return 0
        finally:
            session.close()
    
    def cleanup_audit_logs(self, days: Optional[int] = None) -> int:
        """تنظيف سجل التدقيق"""
        session = self.Session()
        try:
            retention_days = days or self.retention_policies['audit_logs']['default']
            if retention_days is None:
                return 0
            
            cutoff_date = datetime.now() - timedelta(days=retention_days)
            
            # حذف السجلات القديمة (استثناء الإجراءات الإدارية)
            deleted = session.query(AuditLog).filter(
                AuditLog.timestamp < cutoff_date,
                AuditLog.action != 'admin.full'  # استثناء الإجراءات الإدارية
            ).delete(synchronize_session=False)
            
            session.commit()
            logger.info(f"✅ تم حذف {deleted} سجل تدقيق قديم")
            return deleted
            
        except Exception as e:
            session.rollback()
            logger.error(f"❌ خطأ في تنظيف سجل التدقيق: {e}")
            return 0
        finally:
            session.close()
    
    def cleanup_all(self) -> dict:
        """تنظيف جميع البيانات"""
        return {
            'documents': self.cleanup_documents(),
            'events': self.cleanup_events(),
            'alerts': self.cleanup_alerts(),
            'audit_logs': self.cleanup_audit_logs()
        }


# Singleton
_retention_manager = None


def get_retention_manager() -> DataRetentionManager:
    """الحصول على Data Retention Manager (Singleton)"""
    global _retention_manager
    if _retention_manager is None:
        _retention_manager = DataRetentionManager()
    return _retention_manager
