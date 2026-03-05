"""
اختبارات Early Warning System
"""

import pytest
from datetime import datetime, timedelta
from core.events.early_warning import (
    EarlyWarningSystem, 
    get_early_warning_system,
    AlertLevel
)
from core.events.metrics import EarlyWarningMetrics, get_early_warning_metrics


class TestSpikeDetection:
    """اختبارات SPIKE Detection"""
    
    def test_detect_spike(self):
        """اختبار كشف SPIKE"""
        system = EarlyWarningSystem()
        
        now = datetime.now()
        # إنشاء مستندات مع spike في آخر bucket
        documents = []
        
        # Baseline: 2 مستندات لكل bucket
        for i in range(8):
            documents.append({
                'id': f"doc_{i}",
                'published_at': now - timedelta(hours=12 - i),
                'source': f"source_{i % 2}",
                'is_duplicate': False
            })
        
        # SPIKE: 10 مستندات في آخر bucket
        for i in range(10):
            documents.append({
                'id': f"doc_spike_{i}",
                'published_at': now - timedelta(hours=1),
                'source': f"source_{i % 3}",
                'is_duplicate': False
            })
        
        alerts = system._detect_spike(documents, dedup_aware=True)
        
        assert len(alerts) > 0
        assert any(a.alert_type == 'SPIKE' for a in alerts)
    
    def test_detect_spike_dedup_aware(self):
        """اختبار كشف SPIKE مع Dedup-aware"""
        system = EarlyWarningSystem()
        
        now = datetime.now()
        documents = []
        
        # Baseline
        for i in range(4):
            documents.append({
                'id': f"doc_{i}",
                'published_at': now - timedelta(hours=12 - i),
                'source': f"source_{i % 2}",
                'is_duplicate': False
            })
        
        # SPIKE مع تكرارات
        for i in range(8):
            documents.append({
                'id': f"doc_spike_{i}",
                'published_at': now - timedelta(hours=1),
                'source': f"source_{i % 2}",
                'is_duplicate': (i >= 4)  # نصفها مكرر
            })
        
        alerts_dedup = system._detect_spike(documents, dedup_aware=True)
        alerts_no_dedup = system._detect_spike(documents, dedup_aware=False)
        
        # مع dedup_aware يجب أن يكون عدد التنبيهات أقل
        assert len(alerts_dedup) <= len(alerts_no_dedup)


class TestEscalationDetection:
    """اختبارات ESCALATION Detection"""
    
    def test_detect_escalation(self):
        """اختبار كشف ESCALATION"""
        system = EarlyWarningSystem()
        
        now = datetime.now()
        events = [
            {
                'id': 'event_1',
                'title': 'حدث متصاعد',
                'source_count': 2,
                'confidence_score': 0.5,
                'first_seen': now - timedelta(hours=3)
            }
        ]
        
        timeline = [
            {
                'event_id': 'event_1',
                'source_count': 2,
                'timestamp': now - timedelta(hours=3)
            },
            {
                'event_id': 'event_1',
                'source_count': 5,  # زيادة كبيرة
                'timestamp': now - timedelta(hours=1)
            }
        ]
        
        alerts = system._detect_escalation(events, timeline)
        
        assert len(alerts) > 0
        assert any('تصاعد' in a.message for a in alerts)


class TestGeoSpreadDetection:
    """اختبارات GEO-SPREAD Detection"""
    
    def test_detect_geo_spread(self):
        """اختبار كشف GEO-SPREAD"""
        system = EarlyWarningSystem()
        
        now = datetime.now()
        events = [
            {
                'id': f'event_{i}',
                'title': f'حدث في موقع {i}',
                'first_seen': now - timedelta(hours=i),
                'geographic_locations': [
                    {'name': f'موقع_{i}', 'confidence': 0.8}
                ]
            }
            for i in range(5)  # 5 مواقع مختلفة
        ]
        
        alerts = system._detect_geo_spread(events)
        
        assert len(alerts) > 0
        assert any(a.alert_type == 'GEO-SPREAD' for a in alerts)


class TestKeyActorDetection:
    """اختبارات KEY-ACTOR Detection"""
    
    def test_detect_key_actor(self):
        """اختبار كشف KEY-ACTOR"""
        system = EarlyWarningSystem()
        
        now = datetime.now()
        events = [
            {
                'id': 'event_1',
                'title': 'حدث يتضمن داعش',
                'first_seen': now - timedelta(hours=12),
                'source_count': 5,
                'confidence_score': 0.8,
                'entities': [
                    {'text': 'داعش', 'label': 'ORGANIZATION'},
                    {'text': 'سوريا', 'label': 'LOCATION'}
                ]
            }
        ]
        
        alerts = system._detect_key_actor(events)
        
        assert len(alerts) > 0
        assert any(a.alert_type == 'KEY-ACTOR' for a in alerts)
    
    def test_calculate_key_actor_importance(self):
        """اختبار حساب أهمية KEY-ACTOR"""
        system = EarlyWarningSystem()
        
        event = {
            'source_count': 5,
            'confidence_score': 0.8
        }
        
        importance = system._calculate_key_actor_importance(
            event,
            actors=['داعش', 'النصرة'],
            actor_types=['terrorism']
        )
        
        assert 0.0 <= importance <= 1.0
        assert importance >= 0.6  # يجب أن يكون عالي الأهمية


class TestExplanation:
    """اختبارات Why-explanation"""
    
    def test_explain_spike(self):
        """اختبار تفسير SPIKE"""
        system = EarlyWarningSystem()
        
        explanation = system._explain_spike(
            count=10,
            baseline=2.0,
            ratio=5.0,
            unique_sources=3,
            dedup_aware=True
        )
        
        # التحقق من وجود المعلومات الأساسية
        assert "10" in explanation or "عشرة" in explanation
        assert "2.0" in explanation or "اثنان" in explanation
        assert "5.0" in explanation or "خمسة" in explanation
        assert "زيادة مفاجئة" in explanation or "spike" in explanation.lower()
    
    def test_explain_escalation(self):
        """اختبار تفسير ESCALATION"""
        system = EarlyWarningSystem()
        
        event = {
            'title': 'حدث مهم',
            'source_count': 5,
            'confidence_score': 0.8
        }
        
        explanation = system._explain_escalation(event, growth_rate=2.5)
        
        assert "لماذا هذا التنبيه" in explanation
        assert "2.5" in explanation
        assert "5" in explanation


class TestMetrics:
    """اختبارات Metrics"""
    
    def test_record_alert(self):
        """اختبار تسجيل تنبيه"""
        metrics = EarlyWarningMetrics()
        
        now = datetime.now()
        metrics.record_alert(
            alert_id="alert_1",
            alert_type="SPIKE",
            event_id="event_1",
            detection_time=now,
            event_first_seen=now - timedelta(hours=1)
        )
        
        assert len(metrics.alert_history) == 1
        assert metrics.alert_history[0]['alert_id'] == "alert_1"
        assert metrics.alert_history[0]['detection_latency_seconds'] is not None
    
    def test_confirm_alert(self):
        """اختبار تأكيد تنبيه"""
        metrics = EarlyWarningMetrics()
        
        now = datetime.now()
        metrics.record_alert(
            alert_id="alert_1",
            alert_type="SPIKE",
            event_id="event_1",
            detection_time=now
        )
        
        metrics.confirm_alert(
            alert_id="alert_1",
            confirmation_time=now + timedelta(minutes=5),
            is_false_positive=False
        )
        
        alert = metrics.alert_history[0]
        assert alert['confirmed'] == True
        assert alert['is_false_positive'] == False
    
    def test_reject_alert(self):
        """اختبار رفض تنبيه"""
        metrics = EarlyWarningMetrics()
        
        now = datetime.now()
        metrics.record_alert(
            alert_id="alert_1",
            alert_type="SPIKE",
            event_id="event_1",
            detection_time=now
        )
        
        metrics.reject_alert(
            alert_id="alert_1",
            rejection_time=now + timedelta(minutes=5)
        )
        
        alert = metrics.alert_history[0]
        assert alert['rejected'] == True
        assert alert['is_false_positive'] == True
    
    def test_get_metrics(self):
        """اختبار الحصول على المقاييس"""
        metrics = EarlyWarningMetrics()
        
        now = datetime.now()
        
        # تسجيل تنبيهات
        for i in range(10):
            metrics.record_alert(
                alert_id=f"alert_{i}",
                alert_type="SPIKE",
                event_id=f"event_{i}",
                detection_time=now - timedelta(hours=i),
                event_first_seen=now - timedelta(hours=i+1)
            )
        
        # تأكيد بعضها
        for i in range(7):
            metrics.confirm_alert(
                alert_id=f"alert_{i}",
                confirmation_time=now,
                is_false_positive=(i >= 5)  # آخر 2 false positives
            )
        
        alert_metrics = metrics.get_metrics()
        
        assert alert_metrics.total_alerts == 10
        assert alert_metrics.confirmed_alerts == 7
        assert alert_metrics.true_positives == 5
        assert alert_metrics.false_positives == 2
        assert alert_metrics.precision > 0.0
    
    def test_get_detection_latency_stats(self):
        """اختبار إحصائيات Detection Latency"""
        metrics = EarlyWarningMetrics()
        
        now = datetime.now()
        
        # تسجيل تنبيهات مع latencies مختلفة
        for i in range(10):
            metrics.record_alert(
                alert_id=f"alert_{i}",
                alert_type="SPIKE",
                event_id=f"event_{i}",
                detection_time=now,
                event_first_seen=now - timedelta(seconds=i * 60)  # latencies مختلفة
            )
        
        stats = metrics.get_detection_latency_stats()
        
        assert 'min' in stats
        assert 'max' in stats
        assert 'avg' in stats
        assert 'p50' in stats
        assert 'p95' in stats
        assert 'p99' in stats


class TestIntegration:
    """اختبارات التكامل"""
    
    def test_full_detection_pipeline(self):
        """اختبار Pipeline الكشف الكامل"""
        system = get_early_warning_system()
        
        now = datetime.now()
        events = [
            {
                'id': 'event_1',
                'title': 'حدث مهم',
                'source_count': 5,
                'confidence_score': 0.8,
                'first_seen': now - timedelta(hours=12),
                'entities': [
                    {'text': 'داعش', 'label': 'ORGANIZATION'}
                ],
                'geographic_locations': [
                    {'name': 'سوريا', 'confidence': 0.9}
                ]
            }
        ]
        
        documents = [
            {
                'id': f'doc_{i}',
                'published_at': now - timedelta(hours=i),
                'source': f'source_{i % 2}',
                'is_duplicate': False
            }
            for i in range(10)
        ]
        
        alerts = system.detect_patterns(
            events=events,
            documents=documents,
            dedup_aware=True
        )
        
        assert len(alerts) > 0
        
        # التحقق من وجود أنواع مختلفة من التنبيهات
        alert_types = [a.alert_type for a in alerts]
        assert any(t in ['SPIKE', 'GEO-SPREAD', 'KEY-ACTOR', 'PATTERN'] for t in alert_types)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
