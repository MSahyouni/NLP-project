"""
RBAC System
نظام الصلاحيات والأدوار
"""

import logging
from typing import List, Optional, Dict
from sqlalchemy.orm import Session
from core.storage.database import get_database_engine, get_session_factory
from core.storage.rbac_models import Role, Permission, user_role_association, role_permission_association
from core.storage.user_model import User
from configs.settings import settings

logger = logging.getLogger(__name__)


class RBACManager:
    """مدير نظام الصلاحيات"""
    
    def __init__(self):
        """تهيئة RBAC Manager"""
        self.engine = get_database_engine(settings.DATABASE_URL)
        self.Session = get_session_factory(self.engine)
        self._initialize_default_roles()
    
    def _initialize_default_roles(self):
        """تهيئة الأدوار والصلاحيات الافتراضية"""
        session = self.Session()
        try:
            # إنشاء الصلاحيات الأساسية (AI-related)
            ai_permissions = [
                {
                    'name': 'ai.review.read',
                    'display_name': 'قراءة مراجعة AI',
                    'resource': 'ai',
                    'action': 'review.read',
                    'description': 'قراءة قائمة مراجعة AI Outputs'
                },
                {
                    'name': 'ai.review.write',
                    'display_name': 'كتابة مراجعة AI',
                    'resource': 'ai',
                    'action': 'review.write',
                    'description': 'مراجعة AI Outputs وإرسال Feedback'
                },
                {
                    'name': 'ai.regenerate',
                    'display_name': 'إعادة توليد AI',
                    'resource': 'ai',
                    'action': 'regenerate',
                    'description': 'إعادة توليد AI Outputs'
                },
                {
                    'name': 'ai.quality.view',
                    'display_name': 'عرض جودة AI',
                    'resource': 'ai',
                    'action': 'quality.view',
                    'description': 'عرض مقاييس جودة AI'
                },
            ]
            
            # إنشاء الصلاحيات الأساسية
            permissions = [
                ('documents.read', 'قراءة المستندات', 'documents', 'read'),
                ('documents.write', 'كتابة المستندات', 'documents', 'write'),
                ('documents.delete', 'حذف المستندات', 'documents', 'delete'),
                ('events.read', 'قراءة الأحداث', 'events', 'read'),
                ('events.write', 'كتابة الأحداث', 'events', 'write'),
                ('events.delete', 'حذف الأحداث', 'events', 'delete'),
                ('sources.read', 'قراءة المصادر', 'sources', 'read'),
                ('sources.write', 'كتابة المصادر', 'sources', 'write'),
                ('sources.delete', 'حذف المصادر', 'sources', 'delete'),
                ('alerts.read', 'قراءة التنبيهات', 'alerts', 'read'),
                ('alerts.write', 'كتابة التنبيهات', 'alerts', 'write'),
                ('ai.use', 'استخدام AI', 'ai', 'use'),
                ('ai.review.read', 'قراءة مراجعة AI', 'ai', 'review.read'),
                ('ai.review.write', 'كتابة مراجعة AI', 'ai', 'review.write'),
                ('ai.regenerate', 'إعادة توليد AI', 'ai', 'regenerate'),
                ('ai.quality.view', 'عرض جودة AI', 'ai', 'quality.view'),
                ('admin.full', 'صلاحيات إدارية كاملة', 'admin', 'full'),
                ('audit.read', 'قراءة سجل التدقيق', 'audit', 'read'),
            ]
            
            for perm_name, display_name, resource, action in permissions:
                existing = session.query(Permission).filter(Permission.name == perm_name).first()
                if not existing:
                    perm = Permission(
                        name=perm_name,
                        display_name=display_name,
                        resource=resource,
                        action=action
                    )
                    session.add(perm)
            
            # إنشاء الأدوار الافتراضية
            roles_config = [
                {
                    'name': 'admin',
                    'display_name': 'مشرف',
                    'description': 'صلاحيات كاملة',
                    'permissions': ['admin.full'],
                    'is_system': True
                },
                {
                    'name': 'analyst',
                    'display_name': 'محلل',
                    'description': 'تحليل البيانات والأحداث',
                    'permissions': [
                        'documents.read', 'documents.write',
                        'events.read', 'events.write',
                        'sources.read', 'sources.write',
                        'alerts.read', 'alerts.write',
                        'ai.use',
                        'ai.review.read', 'ai.review.write',
                        'ai.quality.view'
                    ],
                    'is_system': True
                },
                {
                    'name': 'viewer',
                    'display_name': 'مستعرض',
                    'description': 'قراءة فقط',
                    'permissions': [
                        'documents.read',
                        'events.read',
                        'sources.read',
                        'alerts.read',
                        'ai.review.read'  # إضافة صلاحية قراءة مراجعة AI
                    ],
                    'is_system': True
                },
                {
                    'name': 'executive',
                    'display_name': 'تنفيذي',
                    'description': 'واجهة مبسطة للقيادة',
                    'permissions': [
                        'documents.read',
                        'events.read',
                        'alerts.read',
                        'ai.use'
                    ],
                    'is_system': True
                }
            ]
            
            for role_config in roles_config:
                role = session.query(Role).filter(Role.name == role_config['name']).first()
                if not role:
                    role = Role(
                        name=role_config['name'],
                        display_name=role_config['display_name'],
                        description=role_config['description'],
                        is_system=role_config['is_system']
                    )
                    session.add(role)
                    session.flush()
                
                # تحديث الصلاحيات للأدوار الموجودة أيضاً (للتأكد من التحديثات)
                existing_permissions = {perm.name for perm in role.permissions}
                for perm_name in role_config['permissions']:
                    if perm_name not in existing_permissions:
                        perm = session.query(Permission).filter(Permission.name == perm_name).first()
                        if perm and perm not in role.permissions:
                            role.permissions.append(perm)
            
            session.commit()
            logger.info("✅ تم تهيئة الأدوار والصلاحيات الافتراضية")
            
        except Exception as e:
            session.rollback()
            logger.error(f"❌ خطأ في تهيئة RBAC: {e}")
        finally:
            session.close()
    
    def assign_role_to_user(self, user_id: str, role_name: str) -> bool:
        """تعيين دور لمستخدم"""
        session = self.Session()
        try:
            user = session.query(User).filter(User.id == user_id).first()
            role = session.query(Role).filter(Role.name == role_name).first()
            
            if not user or not role:
                return False
            
            if role not in user.roles:
                user.roles.append(role)
                session.commit()
                logger.info(f"✅ تم تعيين دور {role_name} للمستخدم {user.username}")
                return True
            
            return False
        except Exception as e:
            session.rollback()
            logger.error(f"❌ خطأ في تعيين الدور: {e}")
            return False
        finally:
            session.close()
    
    def check_permission(self, user_id: str, permission_name: str) -> bool:
        """التحقق من صلاحية مستخدم"""
        session = self.Session()
        try:
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                return False
            
            # التحقق من الصلاحيات من خلال الأدوار
            for role in user.roles:
                for perm in role.permissions:
                    if perm.name == permission_name or perm.name == 'admin.full':
                        return True
            
            return False
        except Exception as e:
            logger.error(f"❌ خطأ في التحقق من الصلاحية: {e}")
            return False
        finally:
            session.close()
    
    def get_user_permissions(self, user_id: str) -> List[str]:
        """الحصول على جميع صلاحيات مستخدم"""
        session = self.Session()
        try:
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                return []
            
            permissions = set()
            for role in user.roles:
                for perm in role.permissions:
                    permissions.add(perm.name)
            
            return list(permissions)
        except Exception as e:
            logger.error(f"❌ خطأ في جلب الصلاحيات: {e}")
            return []
        finally:
            session.close()
    
    def get_user_roles(self, user_id: str) -> List[str]:
        """الحصول على أدوار مستخدم"""
        session = self.Session()
        try:
            user = session.query(User).filter(User.id == user_id).first()
            if not user:
                return []
            
            return [role.name for role in user.roles]
        except Exception as e:
            logger.error(f"❌ خطأ في جلب الأدوار: {e}")
            return []
        finally:
            session.close()


# Singleton
_rbac_manager = None


def get_rbac_manager() -> RBACManager:
    """الحصول على RBAC Manager (Singleton)"""
    global _rbac_manager
    if _rbac_manager is None:
        _rbac_manager = RBACManager()
    return _rbac_manager
