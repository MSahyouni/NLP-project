"""
اختبارات Event Lifecycle و Human-in-the-loop
"""

import pytest
from datetime import datetime, timedelta
from core.events.event_engine import EventEngine, EventStatus, get_event_engine
from core.events.event_engine import EventTimelineEntry


class TestEventLifecycle:
    """اختبارات Event Lifecycle"""
    
    def test_status_transitions(self):
        """اختبار انتقالات الحالة"""
        engine = EventEngine()
        
        # Emerging → Active (مسموح)
        assert engine.can_transition_to(EventStatus.EMERGING, EventStatus.ACTIVE) == True
        
        # Active → Escalating (مسموح)
        assert engine.can_transition_to(EventStatus.ACTIVE, EventStatus.ESCALATING) == True
        
        # Escalating → Resolved (مسموح)
        assert engine.can_transition_to(EventStatus.ESCALATING, EventStatus.RESOLVED) == True
        
        # Resolved → Archived (مسموح)
        assert engine.can_transition_to(EventStatus.RESOLVED, EventStatus.ARCHIVED) == True
        
        # Archived → Active (غير مسموح)
        assert engine.can_transition_to(EventStatus.ARCHIVED, EventStatus.ACTIVE) == False
        
        # Emerging → Archived (مسموح)
        assert engine.can_transition_to(EventStatus.EMERGING, EventStatus.ARCHIVED) == True
    
    def test_transition_event_status(self):
        """اختبار انتقال حالة الحدث"""
        engine = EventEngine()
        
        # انتقال صحيح
        result = engine.transition_event_status(
            event_id="test_event_1",
            current_status=EventStatus.EMERGING,
            target_status=EventStatus.ACTIVE,
            user_id="user_1",
            reason="حدث نشط"
        )
        assert result == True
        
        # انتقال غير صحيح
        result = engine.transition_event_status(
            event_id="test_event_2",
            current_status=EventStatus.ARCHIVED,
            target_status=EventStatus.ACTIVE,
            user_id="user_1",
            reason="محاولة غير صحيحة"
        )
        assert result == False
    
    def test_update_event_status_automatically(self):
        """اختبار التحديث التلقائي لحالة الحدث"""
        engine = EventEngine()
        
        now = datetime.now()
        timeline = [
            EventTimelineEntry(
                timestamp=now - timedelta(hours=2),
                action="created",
                source_count=1,
                confidence_score=0.3
            ),
            EventTimelineEntry(
                timestamp=now - timedelta(hours=1),
                action="updated",
                source_count=3,
                confidence_score=0.7
            )
        ]
        
        # تحديث تلقائي
        new_status = engine.update_event_status_automatically(
            event_id="test_event_1",
            source_count=3,
            confidence_score=0.7,
            first_seen=now - timedelta(hours=2),
            last_updated=now - timedelta(hours=1),
            timeline=timeline,
            manual_override=False
        )
        
        assert new_status is not None
        assert new_status in [EventStatus.ACTIVE, EventStatus.ESCALATING]
        
        # مع Manual Override
        new_status = engine.update_event_status_automatically(
            event_id="test_event_2",
            source_count=3,
            confidence_score=0.7,
            first_seen=now - timedelta(hours=2),
            last_updated=now - timedelta(hours=1),
            timeline=timeline,
            manual_override=True
        )
        
        assert new_status is None  # يجب أن يكون None مع Manual Override


class TestHumanInTheLoop:
    """اختبارات Human-in-the-loop"""
    
    def test_confirm_event(self):
        """اختبار تأكيد حدث"""
        engine = EventEngine()
        
        result = engine.confirm_event(
            event_id="test_event_1",
            user_id="user_1",
            username="test_user",
            reason="حدث مؤكد"
        )
        
        assert result == True
    
    def test_reject_event(self):
        """اختبار رفض حدث"""
        engine = EventEngine()
        
        result = engine.reject_event(
            event_id="test_event_1",
            user_id="user_1",
            username="test_user",
            reason="حدث غير صحيح"
        )
        
        assert result == True
    
    def test_merge_events(self):
        """اختبار دمج الأحداث"""
        engine = EventEngine()
        
        event_ids = ["event_1", "event_2", "event_3"]
        merged_id = engine.merge_events(
            event_ids=event_ids,
            user_id="user_1",
            username="test_user",
            reason="أحداث متشابهة"
        )
        
        assert merged_id is not None
        assert merged_id == "event_1"  # أول حدث
    
    def test_merge_events_insufficient(self):
        """اختبار دمج أحداث غير كافية"""
        engine = EventEngine()
        
        merged_id = engine.merge_events(
            event_ids=["event_1"],  # حدث واحد فقط
            user_id="user_1",
            username="test_user"
        )
        
        assert merged_id is None
    
    def test_split_event(self):
        """اختبار تقسيم حدث"""
        engine = EventEngine()
        
        document_groups = [
            ["doc_1", "doc_2"],
            ["doc_3", "doc_4"],
            ["doc_5"]
        ]
        
        new_event_ids = engine.split_event(
            event_id="event_1",
            document_groups=document_groups,
            user_id="user_1",
            username="test_user",
            reason="تقسيم منطقي"
        )
        
        assert len(new_event_ids) == 3
        assert all(id.startswith("event_1_split_") for id in new_event_ids)
    
    def test_split_event_insufficient(self):
        """اختبار تقسيم حدث بمجموعة واحدة فقط"""
        engine = EventEngine()
        
        new_event_ids = engine.split_event(
            event_id="event_1",
            document_groups=[["doc_1", "doc_2"]],  # مجموعة واحدة فقط
            user_id="user_1",
            username="test_user"
        )
        
        assert len(new_event_ids) == 0


class TestEventStatusDetermination:
    """اختبارات تحديد حالة الحدث"""
    
    def test_determine_emerging_status(self):
        """اختبار تحديد حالة Emerging"""
        engine = EventEngine()
        
        now = datetime.now()
        status = engine.determine_event_status(
            source_count=1,
            confidence_score=0.3,
            first_seen=now - timedelta(hours=12),
            last_updated=now - timedelta(hours=12),
            timeline=[],
        )
        
        assert status == EventStatus.EMERGING
    
    def test_determine_active_status(self):
        """اختبار تحديد حالة Active"""
        engine = EventEngine()
        
        now = datetime.now()
        timeline = [
            EventTimelineEntry(
                timestamp=now - timedelta(hours=2),
                action="created",
                source_count=2,
                confidence_score=0.5
            )
        ]
        
        status = engine.determine_event_status(
            source_count=2,
            confidence_score=0.6,
            first_seen=now - timedelta(hours=2),
            last_updated=now - timedelta(hours=1),
            timeline=timeline,
        )
        
        assert status == EventStatus.ACTIVE
    
    def test_determine_escalating_status(self):
        """اختبار تحديد حالة Escalating"""
        engine = EventEngine()
        
        now = datetime.now()
        timeline = [
            EventTimelineEntry(
                timestamp=now - timedelta(hours=3),
                action="created",
                source_count=2,
                confidence_score=0.5
            ),
            EventTimelineEntry(
                timestamp=now - timedelta(hours=1),
                action="updated",
                source_count=5,  # زيادة كبيرة
                confidence_score=0.8
            )
        ]
        
        status = engine.determine_event_status(
            source_count=5,
            confidence_score=0.8,
            first_seen=now - timedelta(hours=3),
            last_updated=now - timedelta(hours=1),
            timeline=timeline,
        )
        
        assert status == EventStatus.ESCALATING
    
    def test_determine_resolved_status(self):
        """اختبار تحديد حالة Resolved"""
        engine = EventEngine()
        
        now = datetime.now()
        # أكثر من 168 ساعة (أسبوع) بدون تحديث
        # يجب أن يكون source_count < 2 أو confidence_score < 0.5 لتجنب ACTIVE
        status = engine.determine_event_status(
            source_count=1,  # أقل من 2 لتجنب ACTIVE
            confidence_score=0.4,  # أقل من 0.5 لتجنب ACTIVE
            first_seen=now - timedelta(days=20),
            last_updated=now - timedelta(hours=200),  # أكثر من أسبوع بدون تحديث
            timeline=[],
        )
        
        assert status == EventStatus.RESOLVED


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
