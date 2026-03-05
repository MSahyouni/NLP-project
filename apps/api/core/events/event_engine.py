"""
Event Engine
محرك الأحداث - قلب النظام
"""

import logging
from typing import List, Dict, Optional
from datetime import datetime, timedelta
from enum import Enum
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


class EventStatus(Enum):
    """حالات الحدث"""
    EMERGING = "emerging"  # ناشئ
    ACTIVE = "active"  # نشط
    ESCALATING = "escalating"  # متصاعد
    RESOLVED = "resolved"  # محلول
    ARCHIVED = "archived"  # مؤرشف


@dataclass
class EventTimelineEntry:
    """إدخال في Timeline الحدث"""
    timestamp: datetime
    action: str  # "created", "updated", "escalated", "resolved"
    source_count: int
    confidence_score: float
    metadata: Dict = field(default_factory=dict)


@dataclass
class GeographicLocation:
    """موقع جغرافي"""
    name: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    region: Optional[str] = None
    country: Optional[str] = None
    confidence: float = 0.0


class EventEngine:
    """محرك الأحداث - يدير دورة حياة الأحداث"""
    
    def __init__(self):
        """تهيئة محرك الأحداث"""
        # معايير الانتقال بين الحالات
        self.status_transitions = {
            EventStatus.EMERGING: {
                'min_sources': 1,
                'min_confidence': 0.3,
                'time_window_hours': 24,
            },
            EventStatus.ACTIVE: {
                'min_sources': 2,
                'min_confidence': 0.5,
                'time_window_hours': 48,
            },
            EventStatus.ESCALATING: {
                'min_sources': 3,
                'min_confidence': 0.7,
                'time_window_hours': 72,
                'source_growth_rate': 1.5,  # زيادة 50% في المصادر
            },
            EventStatus.RESOLVED: {
                'no_new_sources_hours': 168,  # أسبوع بدون مصادر جديدة
                'min_confidence_drop': 0.2,  # انخفاض الثقة
            },
        }
        
        logger.info("تم تهيئة Event Engine")
    
    def calculate_confidence_score(
        self, 
        source_count: int, 
        source_trust_scores: List[float] = None,
        recency_hours: float = None,
        entity_consistency: float = None,
        unique_sources: int = None
    ) -> float:
        """
        حساب Event Confidence Score محسّن
        حسب (عدد المصادر الفريدة + trust_score + حداثة + entity consistency)
        
        Args:
            source_count: عدد المصادر
            source_trust_scores: قائمة Trust Scores للمصادر
            recency_hours: عدد الساعات منذ آخر تحديث (للحداثة)
            entity_consistency: درجة اتساق الكيانات (0.0 - 1.0)
            unique_sources: عدد المصادر الفريدة (إذا كان مختلفاً عن source_count)
            
        Returns:
            درجة الثقة (0.0 - 1.0)
        """
        # 1. عامل عدد المصادر الفريدة (30%)
        if unique_sources is not None:
            source_factor = min(0.3 + (unique_sources * 0.05), 0.9)
        else:
            source_factor = min(0.3 + (source_count * 0.05), 0.9)
        
        # 2. عامل Trust Score (25%)
        if source_trust_scores and len(source_trust_scores) > 0:
            avg_trust = sum(source_trust_scores) / len(source_trust_scores)
            # مكافأة للمصادر عالية الثقة
            if avg_trust >= 0.8:
                trust_factor = 0.95
            elif avg_trust >= 0.6:
                trust_factor = 0.75
            elif avg_trust >= 0.4:
                trust_factor = 0.55
            else:
                trust_factor = 0.35
        else:
            trust_factor = 0.5  # افتراضي
        
        # 3. عامل الحداثة (25%)
        if recency_hours is not None:
            if recency_hours <= 1:  # أقل من ساعة
                recency_factor = 1.0
            elif recency_hours <= 6:  # أقل من 6 ساعات
                recency_factor = 0.9
            elif recency_hours <= 24:  # أقل من يوم
                recency_factor = 0.75
            elif recency_hours <= 72:  # أقل من 3 أيام
                recency_factor = 0.6
            elif recency_hours <= 168:  # أقل من أسبوع
                recency_factor = 0.4
            else:
                recency_factor = 0.2
        else:
            recency_factor = 0.5  # افتراضي
        
        # 4. عامل Entity Consistency (20%)
        if entity_consistency is not None:
            # كلما كانت الكيانات أكثر اتساقاً، زادت الثقة
            consistency_factor = entity_consistency
        else:
            consistency_factor = 0.5  # افتراضي
        
        # حساب المتوسط المرجح
        confidence = (
            source_factor * 0.30 +
            trust_factor * 0.25 +
            recency_factor * 0.25 +
            consistency_factor * 0.20
        )
        
        return min(max(confidence, 0.0), 1.0)
    
    def calculate_entity_consistency(
        self,
        documents: List[Dict],
        entities: List[Dict] = None
    ) -> float:
        """
        حساب درجة اتساق الكيانات بين المستندات
        
        Args:
            documents: قائمة المستندات
            entities: قائمة الكيانات (اختياري)
            
        Returns:
            درجة الاتساق (0.0 - 1.0)
        """
        if not documents:
            return 0.0
        
        # استخراج الكيانات من جميع المستندات
        all_entities = []
        
        for doc in documents:
            doc_metadata = doc.get('metadata', {})
            if isinstance(doc_metadata, dict):
                doc_entities = doc_metadata.get('entities', [])
                for entity in doc_entities:
                    if isinstance(entity, dict):
                        all_entities.append(entity.get('text', '').lower())
                    elif isinstance(entity, str):
                        all_entities.append(entity.lower())
        
        # إضافة الكيانات المباشرة
        if entities:
            for entity in entities:
                if isinstance(entity, dict):
                    all_entities.append(entity.get('text', '').lower())
                elif isinstance(entity, str):
                    all_entities.append(entity.lower())
        
        if not all_entities:
            return 0.0
        
        # حساب تكرار الكيانات
        from collections import Counter
        entity_counts = Counter(all_entities)
        
        # الكيانات التي تظهر في أكثر من مستند = اتساق أعلى
        consistent_entities = sum(1 for count in entity_counts.values() if count > 1)
        total_unique_entities = len(entity_counts)
        
        if total_unique_entities == 0:
            return 0.0
        
        # نسبة الكيانات المتسقة
        consistency_ratio = consistent_entities / total_unique_entities
        
        # مكافأة لعدد المستندات (كلما زاد عدد المستندات، زادت الثقة في الاتساق)
        doc_count_factor = min(len(documents) / 5.0, 1.0)  # 5 مستندات = عامل كامل
        
        # حساب النتيجة النهائية
        consistency_score = (consistency_ratio * 0.7) + (doc_count_factor * 0.3)
        
        return min(max(consistency_score, 0.0), 1.0)
    
    def determine_event_status(
        self,
        source_count: int,
        confidence_score: float,
        first_seen: datetime,
        last_updated: datetime,
        timeline: List[EventTimelineEntry],
        source_trust_scores: List[float] = None
    ) -> EventStatus:
        """
        تحديد حالة الحدث بناءً على معايير متعددة
        
        Args:
            source_count: عدد المصادر
            confidence_score: درجة الثقة
            first_seen: وقت أول ظهور
            last_updated: وقت آخر تحديث
            timeline: Timeline الحدث
            source_trust_scores: Trust Scores للمصادر
            
        Returns:
            حالة الحدث
        """
        now = datetime.now()
        age_hours = (now - first_seen).total_seconds() / 3600
        
        # 1. Emerging: حدث جديد
        if source_count == 1 and age_hours < 24:
            return EventStatus.EMERGING
        
        # 2. Active: حدث نشط
        if source_count >= 2 and confidence_score >= 0.5:
            # التحقق من النمو
            if len(timeline) >= 2:
                recent_growth = self._calculate_source_growth(timeline[-2:])
                if recent_growth > 1.5:  # نمو أكثر من 50%
                    return EventStatus.ESCALATING
            return EventStatus.ACTIVE
        
        # 3. Escalating: حدث متصاعد
        if source_count >= 3 and confidence_score >= 0.7:
            if len(timeline) >= 2:
                recent_growth = self._calculate_source_growth(timeline[-3:])
                if recent_growth > 1.5:
                    return EventStatus.ESCALATING
        
        # 4. Resolved: حدث محلول
        hours_since_update = (now - last_updated).total_seconds() / 3600
        if hours_since_update > 168:  # أسبوع بدون تحديث
            return EventStatus.RESOLVED
        
        # افتراضي: Active
        return EventStatus.ACTIVE
    
    def _calculate_source_growth(self, timeline_entries: List[EventTimelineEntry]) -> float:
        """حساب معدل نمو المصادر"""
        if len(timeline_entries) < 2:
            return 1.0
        
        old_count = timeline_entries[0].source_count
        new_count = timeline_entries[-1].source_count
        
        if old_count == 0:
            return float('inf') if new_count > 0 else 1.0
        
        return new_count / old_count
    
    def build_event_timeline(
        self,
        documents: List[Dict],
        first_seen: datetime
    ) -> List[EventTimelineEntry]:
        """
        بناء Timeline للحدث
        
        Args:
            documents: قائمة المستندات المرتبطة بالحدث
            first_seen: وقت أول ظهور
            
        Returns:
            قائمة Timeline Entries
        """
        timeline = []
        
        # تجميع المستندات حسب الوقت
        sorted_docs = sorted(documents, key=lambda x: x.get('published_at', first_seen))
        
        # إنشاء Timeline Entries
        source_counts = {}
        for doc in sorted_docs:
            timestamp = doc.get('published_at', first_seen)
            date_key = timestamp.date()
            
            if date_key not in source_counts:
                source_counts[date_key] = 0
            source_counts[date_key] += 1
        
        # بناء Timeline
        cumulative_sources = 0
        for date_key in sorted(source_counts.keys()):
            cumulative_sources += source_counts[date_key]
            timestamp = datetime.combine(date_key, datetime.min.time())
            
            # حساب Confidence Score (بسيط للـ Timeline)
            confidence = self.calculate_confidence_score(
                source_count=cumulative_sources,
                recency_hours=(datetime.now() - timestamp).total_seconds() / 3600
            )
            
            entry = EventTimelineEntry(
                timestamp=timestamp,
                action="updated" if cumulative_sources > 1 else "created",
                source_count=cumulative_sources,
                confidence_score=confidence,
                metadata={
                    'new_sources': source_counts[date_key],
                }
            )
            timeline.append(entry)
        
        return timeline
    
    def extract_geographic_locations(
        self,
        documents: List[Dict],
        entities: List[Dict] = None
    ) -> List[GeographicLocation]:
        """
        استخراج المواقع الجغرافية المرتبطة بالحدث
        
        Args:
            documents: قائمة المستندات
            entities: قائمة الكيانات (اختياري)
            
        Returns:
            قائمة المواقع الجغرافية
        """
        locations = []
        location_counts = {}
        
        # استخراج من الكيانات
        if entities:
            for entity in entities:
                if entity.get('label') == 'LOCATION':
                    loc_name = entity.get('text', '').strip()
                    if loc_name:
                        if loc_name not in location_counts:
                            location_counts[loc_name] = 0
                        location_counts[loc_name] += 1
        
        # استخراج من المستندات (من metadata إذا كان موجوداً)
        for doc in documents:
            doc_metadata = doc.get('metadata', {})
            if 'events' in doc_metadata:
                for event in doc_metadata['events']:
                    if event.get('where'):
                        loc_name = event['where'].strip()
                        if loc_name:
                            if loc_name not in location_counts:
                                location_counts[loc_name] = 0
                            location_counts[loc_name] += 1
        
        # إنشاء GeographicLocation objects
        for loc_name, count in location_counts.items():
            confidence = min(0.5 + (count * 0.1), 1.0)
            
            location = GeographicLocation(
                name=loc_name,
                confidence=confidence,
            )
            locations.append(location)
        
        # ترتيب حسب الثقة
        locations.sort(key=lambda x: x.confidence, reverse=True)
        
        return locations
    
    def merge_events_over_time(
        self,
        events: List[Dict],
        time_window_hours: int = 24
    ) -> List[Dict]:
        """
        دمج الأحداث عبر الزمن
        
        Args:
            events: قائمة الأحداث
            time_window_hours: نافذة الوقت للدمج
            
        Returns:
            قائمة الأحداث المدمجة
        """
        if not events:
            return []
        
        # ترتيب الأحداث حسب الوقت
        sorted_events = sorted(events, key=lambda x: x.get('first_seen', datetime.now()))
        
        merged = []
        current_event = sorted_events[0]
        
        for event in sorted_events[1:]:
            time_diff = (event.get('first_seen', datetime.now()) - 
                        current_event.get('first_seen', datetime.now())).total_seconds() / 3600
            
            # إذا كان الحدث ضمن نافذة الوقت، دمجه
            if time_diff <= time_window_hours:
                # دمج المستندات
                current_docs = current_event.get('documents', [])
                new_docs = event.get('documents', [])
                current_event['documents'] = list(set(current_docs + new_docs))
                
                # تحديث عدد المصادر
                current_event['source_count'] = len(current_event['documents'])
                
                # تحديث Confidence Score (بسيط للدمج)
                current_event['confidence_score'] = self.calculate_confidence_score(
                    source_count=current_event['source_count']
                )
                
                # تحديث last_updated
                current_event['last_updated'] = max(
                    current_event.get('last_updated', datetime.now()),
                    event.get('last_updated', datetime.now())
                )
            else:
                # حدث جديد، حفظ الحدث الحالي وبدء جديد
                merged.append(current_event)
                current_event = event
        
        # إضافة آخر حدث
        merged.append(current_event)
        
        return merged
    
    def update_event_status_automatically(
        self,
        event_id: str,
        source_count: int,
        confidence_score: float,
        first_seen: datetime,
        last_updated: datetime,
        timeline: List[EventTimelineEntry],
        source_trust_scores: List[float] = None,
        manual_override: bool = False
    ) -> EventStatus:
        """
        تحديث حالة الحدث تلقائياً
        
        Args:
            event_id: معرف الحدث
            source_count: عدد المصادر
            confidence_score: درجة الثقة
            first_seen: وقت أول ظهور
            last_updated: وقت آخر تحديث
            timeline: Timeline الحدث
            source_trust_scores: Trust Scores للمصادر
            manual_override: هل تم تعطيل التحديث التلقائي؟
            
        Returns:
            حالة الحدث الجديدة
        """
        if manual_override:
            logger.debug(f"⏭️  التحديث التلقائي معطل للحدث {event_id} (Manual Override)")
            return None
        
        new_status = self.determine_event_status(
            source_count=source_count,
            confidence_score=confidence_score,
            first_seen=first_seen,
            last_updated=last_updated,
            timeline=timeline,
            source_trust_scores=source_trust_scores
        )
        
        logger.info(f"🔄 تحديث تلقائي لحالة الحدث {event_id}: {new_status.value}")
        return new_status
    
    def can_transition_to(
        self,
        current_status: EventStatus,
        target_status: EventStatus
    ) -> bool:
        """
        التحقق من إمكانية الانتقال من حالة إلى أخرى
        
        Args:
            current_status: الحالة الحالية
            target_status: الحالة المستهدفة
            
        Returns:
            True إذا كان الانتقال مسموحاً
        """
        # قواعد الانتقال المسموحة
        allowed_transitions = {
            EventStatus.EMERGING: [EventStatus.ACTIVE, EventStatus.RESOLVED, EventStatus.ARCHIVED],
            EventStatus.ACTIVE: [EventStatus.ESCALATING, EventStatus.RESOLVED, EventStatus.ARCHIVED],
            EventStatus.ESCALATING: [EventStatus.ACTIVE, EventStatus.RESOLVED, EventStatus.ARCHIVED],
            EventStatus.RESOLVED: [EventStatus.ACTIVE, EventStatus.ARCHIVED],
            EventStatus.ARCHIVED: []  # لا يمكن الانتقال من Archived
        }
        
        allowed = allowed_transitions.get(current_status, [])
        return target_status in allowed
    
    def transition_event_status(
        self,
        event_id: str,
        current_status: EventStatus,
        target_status: EventStatus,
        user_id: Optional[str] = None,
        reason: Optional[str] = None
    ) -> bool:
        """
        الانتقال من حالة إلى أخرى (مع التحقق)
        
        Args:
            event_id: معرف الحدث
            current_status: الحالة الحالية
            target_status: الحالة المستهدفة
            user_id: معرف المستخدم (للـ Audit Log)
            reason: سبب الانتقال
            
        Returns:
            True إذا نجح الانتقال
        """
        if not self.can_transition_to(current_status, target_status):
            logger.warning(
                f"⚠️  الانتقال غير مسموح: {current_status.value} → {target_status.value} "
                f"للحدث {event_id}"
            )
            return False
        
        logger.info(
            f"✅ انتقال حالة الحدث {event_id}: {current_status.value} → {target_status.value} "
            f"(User: {user_id}, Reason: {reason})"
        )
        
        return True
    
    def confirm_event(
        self,
        event_id: str,
        user_id: str,
        username: str,
        reason: Optional[str] = None
    ) -> bool:
        """
        تأكيد حدث (Human-in-the-loop)
        
        Args:
            event_id: معرف الحدث
            user_id: معرف المستخدم
            username: اسم المستخدم
            reason: سبب التأكيد
            
        Returns:
            True إذا نجح التأكيد
        """
        try:
            from core.auth.audit import get_audit_logger
            audit_logger = get_audit_logger()
            
            audit_logger.log(
                user_id=user_id,
                username=username,
                action="confirm",
                resource_type="event",
                resource_id=event_id,
                details={
                    "reason": reason,
                    "action": "event_confirmed"
                }
            )
            
            logger.info(f"✅ تم تأكيد الحدث {event_id} بواسطة {username}")
            return True
            
        except Exception as e:
            logger.error(f"❌ خطأ في confirm_event: {e}")
            return False
    
    def reject_event(
        self,
        event_id: str,
        user_id: str,
        username: str,
        reason: Optional[str] = None
    ) -> bool:
        """
        رفض حدث (Human-in-the-loop)
        
        Args:
            event_id: معرف الحدث
            user_id: معرف المستخدم
            username: اسم المستخدم
            reason: سبب الرفض
            
        Returns:
            True إذا نجح الرفض
        """
        try:
            from core.auth.audit import get_audit_logger
            audit_logger = get_audit_logger()
            
            audit_logger.log(
                user_id=user_id,
                username=username,
                action="reject",
                resource_type="event",
                resource_id=event_id,
                details={
                    "reason": reason,
                    "action": "event_rejected"
                }
            )
            
            logger.info(f"❌ تم رفض الحدث {event_id} بواسطة {username}: {reason}")
            return True
            
        except Exception as e:
            logger.error(f"❌ خطأ في reject_event: {e}")
            return False
    
    def merge_events(
        self,
        event_ids: List[str],
        user_id: str,
        username: str,
        reason: Optional[str] = None
    ) -> Optional[str]:
        """
        دمج عدة أحداث في حدث واحد (Human-in-the-loop)
        
        Args:
            event_ids: قائمة معرفات الأحداث للدمج
            user_id: معرف المستخدم
            username: اسم المستخدم
            reason: سبب الدمج
            
        Returns:
            معرف الحدث المدمج أو None
        """
        if len(event_ids) < 2:
            logger.warning("⚠️  يجب أن يكون هناك على الأقل حدثين للدمج")
            return None
        
        try:
            from core.auth.audit import get_audit_logger
            audit_logger = get_audit_logger()
            
            # تسجيل Audit Log
            audit_logger.log(
                user_id=user_id,
                username=username,
                action="merge",
                resource_type="event",
                resource_id=",".join(event_ids),
                details={
                    "event_ids": event_ids,
                    "reason": reason,
                    "action": "events_merged"
                }
            )
            
            logger.info(f"🔗 تم دمج الأحداث {event_ids} بواسطة {username}")
            
            # ملاحظة: الدمج الفعلي في قاعدة البيانات سيتم في API endpoint
            # هذا الدالة فقط تسجل الإجراء
            return event_ids[0]  # إرجاع أول حدث كمعرف للحدث المدمج
            
        except Exception as e:
            logger.error(f"❌ خطأ في merge_events: {e}")
            return None
    
    def split_event(
        self,
        event_id: str,
        document_groups: List[List[str]],
        user_id: str,
        username: str,
        reason: Optional[str] = None
    ) -> List[str]:
        """
        تقسيم حدث إلى عدة أحداث (Human-in-the-loop)
        
        Args:
            event_id: معرف الحدث الأصلي
            document_groups: قائمة مجموعات المستندات (كل مجموعة = حدث جديد)
            user_id: معرف المستخدم
            username: اسم المستخدم
            reason: سبب التقسيم
            
        Returns:
            قائمة معرفات الأحداث الجديدة
        """
        if len(document_groups) < 2:
            logger.warning("⚠️  يجب أن يكون هناك على الأقل مجموعتين من المستندات للتقسيم")
            return []
        
        try:
            from core.auth.audit import get_audit_logger
            audit_logger = get_audit_logger()
            
            # تسجيل Audit Log
            audit_logger.log(
                user_id=user_id,
                username=username,
                action="split",
                resource_type="event",
                resource_id=event_id,
                details={
                    "original_event_id": event_id,
                    "document_groups": document_groups,
                    "reason": reason,
                    "action": "event_split"
                }
            )
            
            logger.info(
                f"✂️  تم تقسيم الحدث {event_id} إلى {len(document_groups)} أحداث "
                f"بواسطة {username}"
            )
            
            # ملاحظة: التقسيم الفعلي في قاعدة البيانات سيتم في API endpoint
            # هذا الدالة فقط تسجل الإجراء
            return [f"{event_id}_split_{i}" for i in range(len(document_groups))]
            
        except Exception as e:
            logger.error(f"❌ خطأ في split_event: {e}")
            return []


# Singleton
_event_engine_instance = None


def get_event_engine() -> EventEngine:
    """الحصول على مثيل Event Engine (Singleton)"""
    global _event_engine_instance
    if _event_engine_instance is None:
        _event_engine_instance = EventEngine()
    return _event_engine_instance
