"""
Learning Loop
ربط قرارات المحلل (Confirm/Reject) بتحديث Thresholds و Trust Scores
"""

import logging
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from collections import defaultdict
from sqlalchemy.orm import Session

from core.storage.database import (
    get_database_engine,
    get_session_factory,
    Source,
    Event
)
from core.ingestion.source_manager import SourceManager
from core.events.early_warning import get_early_warning_system
from core.events.metrics import get_early_warning_metrics
from configs.settings import settings

logger = logging.getLogger(__name__)


class LearningLoop:
    """نظام التعلم من قرارات المحلل"""
    
    def __init__(self):
        """تهيئة Learning Loop"""
        self.engine = get_database_engine(settings.DATABASE_URL)
        self.Session = get_session_factory(self.engine)
        self.source_manager = SourceManager()
        self.warning_system = get_early_warning_system()
        self.warning_metrics = get_early_warning_metrics()
        
        # معاملات التعلم
        self.learning_rate = 0.1  # معدل التعلم (10%)
        self.min_updates = 5  # الحد الأدنى من التحديثات قبل التطبيق
        
        # تتبع التحديثات
        self.source_updates = defaultdict(list)  # source_id -> [(trust_score, timestamp)]
        self.threshold_updates = defaultdict(list)  # threshold_type -> [(value, timestamp)]
        
        logger.info("تم تهيئة Learning Loop")
    
    def on_event_confirmed(
        self,
        event_id: str,
        user_id: str,
        sources: List[str]
    ):
        """
        عند تأكيد حدث - تحديث Trust Scores للمصادر
        
        Args:
            event_id: معرف الحدث
            user_id: معرف المستخدم
            sources: قائمة معرفات المصادر
        """
        session = self.Session()
        try:
            for source_id in sources:
                source = session.query(Source).filter(Source.id == source_id).first()
                if not source:
                    continue
                
                # زيادة Trust Score تدريجياً
                old_trust = source.trust_score
                new_trust = min(1.0, old_trust + (self.learning_rate * 0.1))
                
                source.trust_score = new_trust
                self.source_updates[source_id].append({
                    'old_trust': old_trust,
                    'new_trust': new_trust,
                    'reason': 'event_confirmed',
                    'timestamp': datetime.now()
                })
                
                logger.debug(
                    f"📈 تحديث Trust Score للمصدر {source.name}: "
                    f"{old_trust:.2f} → {new_trust:.2f} (Event Confirmed)"
                )
            
            session.commit()
            
        except Exception as e:
            session.rollback()
            logger.error(f"❌ خطأ في on_event_confirmed: {e}")
        finally:
            session.close()
    
    def on_event_rejected(
        self,
        event_id: str,
        user_id: str,
        sources: List[str],
        reason: Optional[str] = None
    ):
        """
        عند رفض حدث - تقليل Trust Scores للمصادر
        
        Args:
            event_id: معرف الحدث
            user_id: معرف المستخدم
            sources: قائمة معرفات المصادر
            reason: سبب الرفض
        """
        session = self.Session()
        try:
            for source_id in sources:
                source = session.query(Source).filter(Source.id == source_id).first()
                if not source:
                    continue
                
                # تقليل Trust Score تدريجياً
                old_trust = source.trust_score
                new_trust = max(0.0, old_trust - (self.learning_rate * 0.15))  # عقوبة أكبر للرفض
                
                source.trust_score = new_trust
                self.source_updates[source_id].append({
                    'old_trust': old_trust,
                    'new_trust': new_trust,
                    'reason': 'event_rejected',
                    'reason_text': reason,
                    'timestamp': datetime.now()
                })
                
                logger.debug(
                    f"📉 تحديث Trust Score للمصدر {source.name}: "
                    f"{old_trust:.2f} → {new_trust:.2f} (Event Rejected)"
                )
            
            session.commit()
            
        except Exception as e:
            session.rollback()
            logger.error(f"❌ خطأ في on_event_rejected: {e}")
        finally:
            session.close()
    
    def on_alert_confirmed(
        self,
        alert_id: str,
        alert_type: str,
        is_false_positive: bool = False
    ):
        """
        عند تأكيد تنبيه - تحديث Thresholds
        
        Args:
            alert_id: معرف التنبيه
            alert_type: نوع التنبيه (SPIKE, ESCALATION, etc.)
            is_false_positive: هل هو False Positive؟
        """
        if is_false_positive:
            # False Positive = زيادة Threshold (تقليل الحساسية)
            self._adjust_threshold(alert_type, increase=True)
        else:
            # True Positive = تقليل Threshold (زيادة الحساسية)
            self._adjust_threshold(alert_type, increase=False)
    
    def on_alert_rejected(
        self,
        alert_id: str,
        alert_type: str
    ):
        """
        عند رفض تنبيه - زيادة Threshold (تقليل الحساسية)
        
        Args:
            alert_id: معرف التنبيه
            alert_type: نوع التنبيه
        """
        self._adjust_threshold(alert_type, increase=True)
    
    def _adjust_threshold(
        self,
        threshold_type: str,
        increase: bool = True
    ):
        """
        تعديل Threshold
        
        Args:
            threshold_type: نوع Threshold
            increase: True = زيادة (تقليل الحساسية), False = تقليل (زيادة الحساسية)
        """
        # الحصول على Threshold الحالي
        adaptive_thresholds = self.warning_system.adaptive_thresholds
        
        if threshold_type not in adaptive_thresholds:
            return
        
        threshold_config = adaptive_thresholds[threshold_type]
        base_threshold = threshold_config.get('base', 0.5)
        adjustment_factor = threshold_config.get('adjustment_factor', 0.05)
        
        # حساب التعديل
        if increase:
            adjustment = adjustment_factor * self.learning_rate
        else:
            adjustment = -adjustment_factor * self.learning_rate
        
        # تطبيق التعديل (مع حدود)
        new_threshold = base_threshold + adjustment
        
        # حدود معقولة
        if threshold_type == 'source_growth':
            new_threshold = max(1.2, min(2.0, new_threshold))
        elif threshold_type == 'confidence_spike':
            new_threshold = max(0.1, min(0.5, new_threshold))
        
        threshold_config['base'] = new_threshold
        
        self.threshold_updates[threshold_type].append({
            'old_value': base_threshold,
            'new_value': new_threshold,
            'increase': increase,
            'timestamp': datetime.now()
        })
        
        logger.info(
            f"🔄 تحديث Threshold '{threshold_type}': "
            f"{base_threshold:.3f} → {new_threshold:.3f} "
            f"({'زيادة' if increase else 'تقليل'})"
        )
    
    def build_review_queue(self) -> Dict:
        """
        بناء قائمة المراجعة (Review Queue)
        
        Returns:
            Dictionary مع قوائم المراجعة
        """
        session = self.Session()
        try:
            # 1. Alerts عالية الخطورة التي لم تُراجع بعد
            high_risk_alerts = []
            alerts = self.warning_metrics.alert_history
            
            for alert in alerts:
                if alert.get('confirmed') or alert.get('rejected'):
                    continue
                
                # حساب خطورة التنبيه
                alert_type = alert.get('alert_type', '')
                risk_score = 0.0
                
                if alert_type == 'KEY-ACTOR':
                    risk_score = 0.9
                elif alert_type == 'SPIKE':
                    risk_score = 0.7
                elif alert_type == 'GEO-SPREAD':
                    risk_score = 0.6
                elif alert_type == 'ESCALATION':
                    risk_score = 0.8
                
                # إضافة إلى القائمة إذا كان عالي الخطورة
                if risk_score >= 0.6:
                    high_risk_alerts.append({
                        'alert_id': alert.get('alert_id'),
                        'alert_type': alert_type,
                        'event_id': alert.get('event_id'),
                        'risk_score': risk_score,
                        'detection_time': alert.get('detection_time')
                    })
            
            # ترتيب حسب الخطورة
            high_risk_alerts.sort(key=lambda x: x['risk_score'], reverse=True)
            
            # 2. أحداث منخفضة الثقة مع مصادر كثيرة (تناقض)
            conflicting_events = []
            events = session.query(Event).filter(
                Event.confidence_score < 0.5,
                Event.source_count >= 3
            ).limit(20).all()
            
            for event in events:
                conflicting_events.append({
                    'event_id': event.id,
                    'title': event.title,
                    'confidence_score': event.confidence_score,
                    'source_count': event.source_count,
                    'conflict_reason': 'Low confidence with many sources',
                    'first_seen': event.first_seen.isoformat() if event.first_seen else None
                })
            
            return {
                'high_risk_alerts': high_risk_alerts[:20],  # Top 20
                'conflicting_events': conflicting_events[:20],  # Top 20
                'total_unreviewed_alerts': len([a for a in alerts if not a.get('confirmed') and not a.get('rejected')]),
                'total_conflicting_events': len(conflicting_events)
            }
            
        except Exception as e:
            logger.error(f"❌ خطأ في build_review_queue: {e}")
            return {
                'high_risk_alerts': [],
                'conflicting_events': [],
                'total_unreviewed_alerts': 0,
                'total_conflicting_events': 0
            }
        finally:
            session.close()
    
    def get_learning_statistics(self) -> Dict:
        """
        الحصول على إحصائيات التعلم
        
        Returns:
            Dictionary مع إحصائيات التعلم
        """
        # إحصائيات Trust Score
        source_stats = {}
        for source_id, updates in self.source_updates.items():
            if len(updates) >= self.min_updates:
                recent_updates = updates[-self.min_updates:]
                avg_change = sum(
                    u['new_trust'] - u['old_trust'] 
                    for u in recent_updates
                ) / len(recent_updates)
                
                source_stats[source_id] = {
                    'total_updates': len(updates),
                    'recent_avg_change': avg_change,
                    'last_update': recent_updates[-1]['timestamp'].isoformat() if recent_updates else None
                }
        
        # إحصائيات Thresholds
        threshold_stats = {}
        for threshold_type, updates in self.threshold_updates.items():
            if len(updates) >= self.min_updates:
                recent_updates = updates[-self.min_updates:]
                current_value = recent_updates[-1]['new_value'] if recent_updates else None
                
                threshold_stats[threshold_type] = {
                    'total_updates': len(updates),
                    'current_value': current_value,
                    'last_update': recent_updates[-1]['timestamp'].isoformat() if recent_updates else None
                }
        
        return {
            'source_updates': source_stats,
            'threshold_updates': threshold_stats,
            'learning_rate': self.learning_rate,
            'min_updates': self.min_updates
        }


# Singleton
_learning_loop_instance = None


def get_learning_loop() -> LearningLoop:
    """الحصول على Learning Loop (Singleton)"""
    global _learning_loop_instance
    if _learning_loop_instance is None:
        _learning_loop_instance = LearningLoop()
    return _learning_loop_instance
