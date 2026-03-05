"""
User Database Model
نموذج المستخدم لقاعدة البيانات
"""

from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text
from sqlalchemy.orm import relationship
from core.storage.database import Base
from core.storage.rbac_models import user_role_association
from datetime import datetime
import uuid


class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    username = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    is_active = Column(Boolean, default=True)
    email = Column(String, nullable=True)
    full_name = Column(String, nullable=True)
    last_login = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)
    user_metadata = Column(Text, nullable=True)  # JSON metadata (تغيير الاسم لأن metadata محجوز)
    
    # العلاقات (جدول الربط user_roles معرّف في rbac_models)
    roles = relationship('Role', secondary=user_role_association, back_populates='users')



# from core.storage.user_model import User  