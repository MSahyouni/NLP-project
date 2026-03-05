"""
Source Manager
إدارة المصادر مع Trust Score و Tagging
"""

import logging
import types
from typing import List, Optional, Dict
from datetime import datetime
from enum import Enum
from sqlalchemy.orm import Session
from core.storage.database import Source, get_database_engine, get_session_factory
from core.ingestion.url_utils import canonicalize_url, normalize_url, get_url_fingerprint
from configs.settings import settings
from core.sources.reliability import grade_from_trust_score

logger = logging.getLogger(__name__)


def _source_to_namespace(source: Source) -> types.SimpleNamespace:
    """نسخ حقول المصدر إلى SimpleNamespace لاستخدامه بعد إغلاق الجلسة."""
    # If reliability_grade isn't set, compute it from trust_score for downstream display/traceability.
    computed_grade = getattr(source, "reliability_grade", None) or grade_from_trust_score(source.trust_score)
    return types.SimpleNamespace(
        id=source.id,
        name=source.name,
        url=source.url,
        canonical_url=getattr(source, "canonical_url", None),
        source_type=source.source_type,
        source_tag=source.source_tag,
        trust_score=source.trust_score,
        profile_type=getattr(source, "profile_type", None),
        reliability_grade=getattr(source, "reliability_grade", None),
        computed_grade=computed_grade,
        bias_vector=getattr(source, "bias_vector", None),
        historical_accuracy=getattr(source, "historical_accuracy", None),
        notes=getattr(source, "notes", None),
        language=getattr(source, "language", "ar"),
        is_active=source.is_active,
        is_enabled=getattr(source, "is_enabled", True),
        last_checked=source.last_checked,
        check_count=source.check_count,
        success_count=source.success_count,
        error_count=source.error_count,
        created_at=source.created_at,
    )


class SourceType(Enum):
    """أنواع المصادر"""
    RSS = "RSS"
    WEB = "WEB"
    TWITTER = "TWITTER"
    API = "API"


class SourceTag(Enum):
    """تصنيفات المصادر"""
    OFFICIAL = "OFFICIAL"  # رسمي (حكومي، مؤسسة رسمية)
    SEMI_OFFICIAL = "SEMI_OFFICIAL"  # شبه رسمي (مؤسسة شبه حكومية)
    MEDIA = "MEDIA"  # إعلام (قناة إخبارية، موقع إخباري)
    INDIVIDUAL = "INDIVIDUAL"  # فردي (حساب شخصي، مدونة)


class SourceManager:
    """مدير المصادر مع Trust Score"""
    
    def __init__(self):
        """تهيئة Source Manager"""
        self.engine = get_database_engine(settings.DATABASE_URL)
        self.Session = get_session_factory(self.engine)
    
    def get_or_create_source(
        self,
        name: str,
        url: str,
        source_type: SourceType,
        source_tag: SourceTag = SourceTag.MEDIA,
        trust_score: float = 0.5,
        metadata: Optional[Dict] = None,
        language: Optional[str] = None,
    ):
        """
        الحصول على مصدر موجود أو إنشاء جديد
        
        Args:
            name: اسم المصدر
            url: رابط المصدر
            source_type: نوع المصدر
            source_tag: تصنيف المصدر
            trust_score: درجة الموثوقية (0.0 - 1.0)
            metadata: معلومات إضافية
            
        Returns:
            SimpleNamespace with id and trust_score (safe to use after session is closed)
        """
        session = self.Session()
        try:
            # البحث عن مصدر موجود
            source = session.query(Source).filter(Source.url == url).first()
            
            if source:
                # تحديث معلومات المصدر
                source.name = name
                source.source_type = source_type.value
                source.source_tag = source_tag.value
                if language is not None:
                    source.language = language
                if metadata:
                    source.meta_data.update(metadata)
                session.commit()
                # قراءة القيم قبل إغلاق الجلسة لتجنب detached instance
                return _source_to_namespace(source)
            
            # إنشاء مصدر جديد
            source = Source(
                name=name,
                url=url,
                source_type=source_type.value,
                source_tag=source_tag.value,
                trust_score=trust_score,
                is_active=True,
                meta_data=metadata or {},
                created_at=datetime.now(),
                language=language or "ar",
            )
            
            session.add(source)
            session.commit()
            logger.info(f"✅ تم إنشاء مصدر جديد: {name} ({source_type.value})")
            return _source_to_namespace(source)
            
        except Exception as e:
            session.rollback()
            logger.error(f"❌ خطأ في get_or_create_source: {e}")
            raise
        finally:
            session.close()
    
    def update_trust_score(self, source_id: str, success: bool):
        """
        تحديث Trust Score بناءً على نجاح/فشل الجلب
        
        Args:
            source_id: معرف المصدر
            success: هل نجح الجلب؟
        """
        session = self.Session()
        try:
            source = session.query(Source).filter(Source.id == source_id).first()
            if not source:
                return
            
            source.check_count += 1
            source.last_checked = datetime.now()
            
            if success:
                source.success_count += 1
                # زيادة Trust Score تدريجياً
                source.trust_score = min(1.0, source.trust_score + 0.01)
            else:
                source.error_count += 1
                # تقليل Trust Score تدريجياً
                source.trust_score = max(0.0, source.trust_score - 0.02)
            
            # حساب Trust Score بناءً على النسبة
            if source.check_count > 0:
                success_rate = source.success_count / source.check_count
                # دمج النسبة مع Trust Score الحالي (70% نسبة، 30% Trust Score الحالي)
                source.trust_score = (success_rate * 0.7) + (source.trust_score * 0.3)
            
            session.commit()
            logger.debug(f"تم تحديث Trust Score للمصدر {source.name}: {source.trust_score:.2f}")
            
        except Exception as e:
            session.rollback()
            logger.error(f"❌ خطأ في update_trust_score: {e}")
        finally:
            session.close()

    def update_source_trust_score(self, source_id: str, trust_score: float) -> bool:
        """تحديث Trust Score لمصدر بقيمة محددة (0.0 - 1.0). يُستخدم من API و Autopilot."""
        session = self.Session()
        try:
            source = session.query(Source).filter(Source.id == source_id).first()
            if not source:
                return False
            source.trust_score = max(0.0, min(1.0, float(trust_score)))
            session.commit()
            return True
        except Exception as e:
            session.rollback()
            logger.error("update_source_trust_score failed: %s", e)
            return False
        finally:
            session.close()

    def disable_source(self, source_id: str) -> bool:
        """تعطيل مصدر (is_enabled=False, is_active=False). يُستخدم من API و Autopilot."""
        session = self.Session()
        try:
            source = session.query(Source).filter(Source.id == source_id).first()
            if not source:
                return False
            source.is_enabled = False
            source.is_active = False
            session.commit()
            return True
        except Exception as e:
            session.rollback()
            logger.error("disable_source failed: %s", e)
            return False
        finally:
            session.close()

    def get_active_sources(
        self,
        source_type: Optional[SourceType] = None,
        min_trust_score: float = 0.0,
        enabled_only: bool = True,
    ) -> List[Source]:
        """
        الحصول على المصادر النشطة
        
        Args:
            source_type: نوع المصدر (اختياري)
            min_trust_score: الحد الأدنى لـ Trust Score
            
        Returns:
            قائمة المصادر
        """
        session = self.Session()
        try:
            query = session.query(Source).filter(
                Source.is_active == True,
                Source.trust_score >= min_trust_score
            )

            # فقط المصادر المفعلة (UI/API يستخدم هذا كـ "enabled_only")
            if enabled_only:
                query = query.filter(Source.is_enabled == True)
            
            if source_type:
                query = query.filter(Source.source_type == source_type.value)
            
            return query.all()
            
        except Exception as e:
            logger.error(f"❌ خطأ في get_active_sources: {e}")
            return []
        finally:
            session.close()
    
    def get_source_by_url(self, url: str) -> Optional[Source]:
        """الحصول على مصدر حسب URL"""
        session = self.Session()
        try:
            return session.query(Source).filter(Source.url == url).first()
        finally:
            session.close()
