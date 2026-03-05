"""
RBAC Models
نماذج نظام الصلاحيات والأدوار
"""

from sqlalchemy import Column, String, Boolean, ForeignKey, Table, DateTime, Text
from sqlalchemy.orm import relationship
from core.storage.database import Base
from datetime import datetime
import uuid


# جدول العلاقات Many-to-Many
user_role_association = Table(
    'user_roles',
    Base.metadata,
    Column('user_id', String, ForeignKey('users.id')),
    Column('role_id', String, ForeignKey('roles.id'))
)

role_permission_association = Table(
    'role_permissions',
    Base.metadata,
    Column('role_id', String, ForeignKey('roles.id')),
    Column('permission_id', String, ForeignKey('permissions.id'))
)


class Role(Base):
    """جدول الأدوار"""
    __tablename__ = 'roles'
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String, unique=True, nullable=False)  # admin, analyst, viewer
    display_name = Column(String, nullable=False)  # مشرف، محلل، مستعرض
    description = Column(Text)
    is_system = Column(Boolean, default=False)  # دور نظام (لا يمكن حذفه)
    created_at = Column(DateTime, default=datetime.now)
    
    # العلاقات
    users = relationship('User', secondary=user_role_association, back_populates='roles')
    permissions = relationship('Permission', secondary=role_permission_association, back_populates='roles')


class Permission(Base):
    """جدول الصلاحيات"""
    __tablename__ = 'permissions'
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String, unique=True, nullable=False)  # documents.read, events.write, etc.
    display_name = Column(String, nullable=False)
    resource = Column(String, nullable=False)  # documents, events, sources, etc.
    action = Column(String, nullable=False)  # read, write, delete, admin
    description = Column(Text)
    created_at = Column(DateTime, default=datetime.now)
    
    # العلاقات
    roles = relationship('Role', secondary=role_permission_association, back_populates='permissions')


class AuditLog(Base):
    """جدول سجل التدقيق"""
    __tablename__ = 'audit_logs'
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, ForeignKey('users.id'), nullable=True)
    username = Column(String, nullable=True)  # نسخ اسم المستخدم (للاحتفاظ به حتى بعد الحذف)
    action = Column(String, nullable=False)  # read, write, delete, login, logout
    resource_type = Column(String, nullable=False)  # document, event, source, etc.
    resource_id = Column(String, nullable=True)  # معرف المورد
    ip_address = Column(String, nullable=True)
    user_agent = Column(String, nullable=True)
    details = Column(Text, nullable=True)  # تفاصيل إضافية (JSON)
    timestamp = Column(DateTime, default=datetime.now, nullable=False)
    
    # فهرسة للبحث السريع
    # Note: sqlite_autoincrement يتم التعامل معه تلقائياً
