"""
Early Warning System
نظام الإنذار المبكر
"""

import logging
from typing import List, Dict, Optional
from datetime import datetime, timedelta
from enum import Enum
from dataclasses import dataclass
from collections import defaultdict

logger = logging.getLogger(__name__)


class AlertLevel(Enum):
    """مستويات التنبيه"""
    TACTICAL = "tactical"  # تكتيكي (قصير المدى)
    OPERATIONAL = "operational"  # عملياتي (متوسط المدى)
    STRATEGIC = "strategic"  # استراتيجي (طويل المدى)


@dataclass
class Alert:
    """تنبيه"""
    id: str
    event_id: str
    alert_type: str  # PATTERN, THRESHOLD, ANOMALY
    level: AlertLevel
    severity: str  # LOW, MEDIUM, HIGH, CRITICAL
    message: str
    explanation: str  # تفسير آلي للتنبيه
    created_at: datetime
    metadata: Dict = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


class EarlyWarningSystem:
    """نظام الإنذار المبكر"""
    
    def __init__(self):
        """تهيئة نظام الإنذار المبكر"""
        # Thresholds ذكية (ليست أرقام ثابتة)
        self.adaptive_thresholds = {
            'source_growth': {
                'base': 1.5,  # نمو 50%
                'adjustment_factor': 0.1,  # تعديل بناءً على السياق
            },
            'confidence_spike': {
                'base': 0.3,  # زيادة 30% في الثقة
                'adjustment_factor': 0.05,
            },
            'time_compression': {
                'base_hours': 24,  # حدث في 24 ساعة
                'adjustment_factor': 0.2,
            },
        }
        
        # أنماط للكشف
        self.patterns = {
            'repetition': {
                'min_repetitions': 3,
                'time_window_hours': 48,
            },
            'escalation': {
                'min_growth_rate': 1.5,
                'time_window_hours': 72,
            },
            'anomaly': {
                'deviation_threshold': 2.0,  # انحراف معياري
            },
        }
        
        # Metrics
        try:
            from core.events.metrics import get_early_warning_metrics
            self.metrics = get_early_warning_metrics()
            logger.info("✅ تم ربط Metrics System")
        except ImportError:
            self.metrics = None
            logger.warning("⚠️  Metrics System غير متاح")
        
        logger.info("تم تهيئة Early Warning System")
    
    def detect_patterns(
        self, 
        events: List[Dict], 
        timeline: List[Dict] = None,
        documents: List[Dict] = None,
        dedup_aware: bool = True,
        thresholds: Optional[Dict[str, float]] = None
    ) -> List[Alert]:
        """
        كشف الأنماط (تكرار + تصاعد + SPIKE + ESCALATION + GEO-SPREAD + KEY-ACTOR)
        
        Args:
            events: قائمة الأحداث
            timeline: Timeline الأحداث (اختياري)
            documents: قائمة المستندات (للـ SPIKE Detection)
            dedup_aware: تجاهل التكرار في الحسابات
            
        Returns:
            قائمة التنبيهات
        """
        alerts = []
        
        # Apply threshold overrides (P2)
        thresholds = thresholds or {}
        try:
            # patterns
            if "repetition_min_repetitions" in thresholds:
                self.patterns["repetition"]["min_repetitions"] = int(thresholds["repetition_min_repetitions"])
            if "repetition_time_window_hours" in thresholds:
                self.patterns["repetition"]["time_window_hours"] = int(thresholds["repetition_time_window_hours"])
            if "escalation_min_growth_rate" in thresholds:
                self.patterns["escalation"]["min_growth_rate"] = float(thresholds["escalation_min_growth_rate"])
            if "escalation_time_window_hours" in thresholds:
                self.patterns["escalation"]["time_window_hours"] = int(thresholds["escalation_time_window_hours"])
            if "anomaly_deviation_threshold" in thresholds:
                self.patterns["anomaly"]["deviation_threshold"] = float(thresholds["anomaly_deviation_threshold"])
        except Exception:
            # do not break detection on invalid thresholds
            pass

        # 1. كشف التكرار
        repetition_alerts = self._detect_repetition(events)
        alerts.extend(repetition_alerts)
        
        # 2. كشف التصاعد (ESCALATION)
        escalation_alerts = self._detect_escalation(events, timeline)
        alerts.extend(escalation_alerts)
        
        # 3. كشف الشذوذ
        anomaly_alerts = self._detect_anomaly(events)
        alerts.extend(anomaly_alerts)
        
        # 4. كشف SPIKE (زيادة مفاجئة)
        if documents:
            spike_window = int(thresholds.get("spike_time_window_hours", 6))
            spike_alerts = self._detect_spike(documents, dedup_aware=dedup_aware, time_window_hours=spike_window)
            alerts.extend(spike_alerts)
        
        # 5. كشف GEO-SPREAD (تمدد جغرافي)
        geo_spread_alerts = self._detect_geo_spread(events)
        alerts.extend(geo_spread_alerts)
        
        # 6. كشف KEY-ACTOR (ظهور جهات حساسة)
        key_actor_alerts = self._detect_key_actor(events)
        alerts.extend(key_actor_alerts)
        
        # تسجيل التنبيهات في Metrics
        if self.metrics:
            for alert in alerts:
                event = next((e for e in events if e.get('id') == alert.event_id), None)
                event_first_seen = event.get('first_seen') if event else None
                
                self.metrics.record_alert(
                    alert_id=alert.id,
                    alert_type=alert.alert_type,
                    event_id=alert.event_id,
                    detection_time=alert.created_at,
                    event_first_seen=event_first_seen
                )
        
        return alerts
    
    def _detect_repetition(self, events: List[Dict]) -> List[Alert]:
        """كشف التكرار"""
        alerts = []
        
        # تجميع الأحداث حسب الفئة
        events_by_category = defaultdict(list)
        for event in events:
            category = event.get('category', 'UNKNOWN')
            events_by_category[category].append(event)
        
        # البحث عن تكرار
        for category, category_events in events_by_category.items():
            if len(category_events) >= self.patterns['repetition']['min_repetitions']:
                # التحقق من نافذة الوقت
                sorted_events = sorted(category_events, key=lambda x: x.get('first_seen', datetime.now()))
                time_span = (sorted_events[-1].get('first_seen', datetime.now()) - 
                           sorted_events[0].get('first_seen', datetime.now())).total_seconds() / 3600
                
                if time_span <= self.patterns['repetition']['time_window_hours']:
                    alert = Alert(
                        id=f"rep_{category}_{datetime.now().timestamp()}",
                        event_id=sorted_events[0].get('id', ''),
                        alert_type='PATTERN',
                        level=AlertLevel.TACTICAL,
                        severity='MEDIUM',
                        message=f"تكرار {len(category_events)} أحداث من فئة {category}",
                        explanation=self._explain_repetition(category, len(category_events), time_span),
                        created_at=datetime.now(),
                        metadata={
                            'category': category,
                            'event_count': len(category_events),
                            'time_span_hours': time_span,
                        }
                    )
                    alerts.append(alert)
        
        return alerts
    
    def _detect_escalation(self, events: List[Dict], timeline: List[Dict] = None) -> List[Alert]:
        """كشف التصاعد"""
        alerts = []
        
        for event in events:
            source_count = event.get('source_count', 0)
            confidence_score = event.get('confidence_score', 0.0)
            
            # إذا كان هناك Timeline، نستخدمه
            if timeline:
                event_timeline = [t for t in timeline if t.get('event_id') == event.get('id')]
                if len(event_timeline) >= 2:
                    growth_rate = self._calculate_growth_rate(event_timeline)
                    
                    if growth_rate >= self.patterns['escalation']['min_growth_rate']:
                        alert = Alert(
                            id=f"esc_{event.get('id', '')}_{datetime.now().timestamp()}",
                            event_id=event.get('id', ''),
                            alert_type='PATTERN',
                            level=AlertLevel.OPERATIONAL,
                            severity='HIGH',
                            message=f"تصاعد في الحدث: {event.get('title', '')}",
                            explanation=self._explain_escalation(event, growth_rate),
                            created_at=datetime.now(),
                            metadata={
                                'growth_rate': growth_rate,
                                'source_count': source_count,
                                'confidence_score': confidence_score,
                            }
                        )
                        alerts.append(alert)
        
        return alerts
    
    def _detect_anomaly(self, events: List[Dict]) -> List[Alert]:
        """كشف الشذوذ"""
        alerts = []
        
        if len(events) < 3:
            return alerts
        
        # حساب المتوسط والانحراف المعياري
        source_counts = [e.get('source_count', 0) for e in events]
        confidence_scores = [e.get('confidence_score', 0.0) for e in events]
        
        if source_counts:
            avg_sources = sum(source_counts) / len(source_counts)
            std_sources = self._calculate_std(source_counts)

            # نافذة زمنية تقريبية لحساب baseline (من بيانات events نفسها)
            try:
                times = [e.get("first_seen") for e in events if e.get("first_seen")]
                if times:
                    t0 = min(times)
                    t1 = max(times)
                    time_span_hours = max(0.0, (t1 - t0).total_seconds() / 3600.0)
                else:
                    time_span_hours = None
            except Exception:
                time_span_hours = None
            
            for event in events:
                source_count = event.get('source_count', 0)
                z_score = abs(source_count - avg_sources) / std_sources if std_sources > 0 else 0.0
                
                if z_score >= self.patterns['anomaly']['deviation_threshold']:
                    alert = Alert(
                        id=f"anom_{event.get('id', '')}_{datetime.now().timestamp()}",
                        event_id=event.get('id', ''),
                        alert_type='ANOMALY',
                        level=AlertLevel.STRATEGIC,
                        severity='HIGH',
                        message=f"شذوذ في الحدث: {event.get('title', '')}",
                        explanation=self._explain_anomaly(
                            event,
                            z_score=z_score,
                            avg_sources=avg_sources,
                            std_sources=std_sources,
                            sample_size=len(source_counts),
                            time_span_hours=time_span_hours,
                        ),
                        created_at=datetime.now(),
                        metadata={
                            'z_score': z_score,
                            'avg_sources': avg_sources,
                            'std_sources': std_sources,
                            'sample_size': len(source_counts),
                            'time_span_hours': time_span_hours,
                            'event_sources': source_count,
                        }
                    )
                    alerts.append(alert)
        
        return alerts
    
    def calculate_adaptive_threshold(
        self,
        threshold_type: str,
        context: Dict = None
    ) -> float:
        """
        حساب Threshold ذكي (ليس رقم ثابت)
        
        Args:
            threshold_type: نوع Threshold
            context: السياق (عدد الأحداث، الوقت، إلخ)
            
        Returns:
            Threshold محسوب
        """
        if threshold_type not in self.adaptive_thresholds:
            return 0.5  # افتراضي
        
        base_threshold = self.adaptive_thresholds[threshold_type]['base']
        adjustment_factor = self.adaptive_thresholds[threshold_type]['adjustment_factor']
        
        # تعديل بناءً على السياق
        adjustment = 0.0
        if context:
            # مثال: إذا كان عدد الأحداث كبير، نخفض Threshold
            event_count = context.get('event_count', 0)
            if event_count > 10:
                adjustment = -adjustment_factor * 0.5
            elif event_count < 3:
                adjustment = adjustment_factor * 0.5
        
        return base_threshold + adjustment
    
    def classify_alert_level(self, alert: Alert, event: Dict) -> AlertLevel:
        """
        تصنيف مستوى التنبيه
        
        Args:
            alert: التنبيه
            event: الحدث المرتبط
            
        Returns:
            مستوى التنبيه
        """
        source_count = event.get('source_count', 0)
        confidence_score = event.get('confidence_score', 0.0)
        age_hours = (datetime.now() - event.get('first_seen', datetime.now())).total_seconds() / 3600
        
        # Tactical: حدث جديد، قصير المدى
        if age_hours < 24 and source_count < 3:
            return AlertLevel.TACTICAL
        
        # Operational: حدث نشط، متوسط المدى
        if 24 <= age_hours < 168 and source_count >= 3:
            return AlertLevel.OPERATIONAL
        
        # Strategic: حدث مهم، طويل المدى
        if age_hours >= 168 and confidence_score >= 0.7:
            return AlertLevel.STRATEGIC
        
        # افتراضي
        return AlertLevel.OPERATIONAL
    
    def _explain_repetition(self, category: str, count: int, time_span: float) -> str:
        """تفسير تنبيه التكرار (مفصل)"""
        rate_per_hour = count / time_span if time_span > 0 else 0
        return (
            f"**لماذا هذا التنبيه؟**\n"
            f"تم اكتشاف {count} أحداث من فئة '{category}' خلال {time_span:.1f} ساعة "
            f"(معدل {rate_per_hour:.2f} حدث/ساعة).\n\n"
            f"**التفاصيل:**\n"
            f"- العدد: {count} أحداث\n"
            f"- الفئة: {category}\n"
            f"- النافذة الزمنية: {time_span:.1f} ساعة\n"
            f"- العتبة: {self.patterns['repetition']['min_repetitions']} أحداث\n\n"
            f"**التفسير:** هذا يشير إلى نمط متكرر قد يتطلب اهتماماً خاصاً. "
            f"التكرار في نفس الفئة خلال فترة قصيرة قد يدل على تطور مستمر أو تصعيد."
        )
    
    def _explain_escalation(self, event: Dict, growth_rate: float) -> str:
        """تفسير تنبيه التصاعد (مفصل)"""
        source_count = event.get('source_count', 0)
        confidence = event.get('confidence_score', 0.0)
        return (
            f"**لماذا هذا التنبيه؟**\n"
            f"الحدث '{event.get('title', '')}' يظهر تصاعداً بمعدل نمو {growth_rate:.2f}x.\n\n"
            f"**التفاصيل:**\n"
            f"- معدل النمو: {growth_rate:.2f}x (زيادة {((growth_rate - 1) * 100):.1f}%)\n"
            f"- عدد المصادر: {source_count}\n"
            f"- درجة الثقة: {confidence:.2f}\n"
            f"- العتبة: {self.patterns['escalation']['min_growth_rate']}x\n\n"
            f"**التفسير:** هذا يشير إلى تطور سريع في الحدث. "
            f"الزيادة الكبيرة في عدد المصادر و/أو درجة الثقة قد تدل على تصعيد في الأهمية."
        )
    
    def _explain_anomaly(
        self,
        event: Dict,
        *,
        z_score: float,
        avg_sources: float,
        std_sources: float,
        sample_size: int,
        time_span_hours: Optional[float] = None,
    ) -> str:
        """تفسير تنبيه الشذوذ (مفصل) - صياغة أدق للقيادة"""
        source_count = event.get("source_count", 0)
        difference = float(source_count) - float(avg_sources)

        # نسبة التغير بالنسبة للمتوسط (إن وُجد)
        if avg_sources > 0:
            pct = (difference / avg_sources) * 100.0
        else:
            pct = 0.0

        # صياغة baseline الزمنية بشكل لطيف
        if time_span_hours is None or time_span_hours <= 0:
            span_txt = "ضمن الفترة الحالية"
        else:
            span_txt = f"خلال نحو {time_span_hours:.0f} ساعة"

        return (
            f"**لماذا هذا التنبيه؟**\n"
            f"رُصد أن الحدث '{event.get('title', '')}' خرج عن النمط المعتاد في **عدد المصادر** "
            f"(درجة الشذوذ z-score = {z_score:.2f} ≥ {self.patterns['anomaly']['deviation_threshold']}).\n\n"
            f"**الأساس (Baseline):**\n"
            f"- تم حساب المتوسط والانحراف المعياري من {sample_size} أحداث {span_txt}.\n\n"
            f"**التفاصيل الرقمية:**\n"
            f"- عدد مصادر هذا الحدث: {source_count}\n"
            f"- متوسط عدد المصادر (baseline): {avg_sources:.1f}\n"
            f"- الفرق عن المتوسط: {difference:+.1f} ({pct:+.1f}%)\n"
            f"- الانحراف المعياري (Std) للـ baseline: {std_sources:.2f}\n"
            f"- درجة الشذوذ (z-score): {z_score:.2f}\n"
            f"- عتبة التنبيه: {self.patterns['anomaly']['deviation_threshold']}\n\n"
            f"**ماذا يعني هذا للقيادة؟**\n"
            f"قد يشير ذلك إلى **زيادة غير معتادة في التغطية/الاهتمام** حول هذا الموضوع مقارنة ببقية الأحداث، "
            f"أو إلى تغير مفاجئ في مصادر الرصد. يُوصى بمراجعة الأدلة المرفقة وتأكيد ما إذا كان الأمر "
            f"تطورًا حقيقيًا أم ضجيجًا إعلاميًا/تكرارًا من مصادر متشابهة."
        )
    
    def _calculate_growth_rate(self, timeline: List[Dict]) -> float:
        """حساب معدل النمو"""
        if len(timeline) < 2:
            return 1.0
        
        old_count = timeline[0].get('source_count', 0)
        new_count = timeline[-1].get('source_count', 0)
        
        if old_count == 0:
            return float('inf') if new_count > 0 else 1.0
        
        return new_count / old_count
    
    def _calculate_std(self, values: List[float]) -> float:
        """حساب الانحراف المعياري"""
        if not values:
            return 0.0
        
        mean = sum(values) / len(values)
        variance = sum((x - mean) ** 2 for x in values) / len(values)
        return variance ** 0.5
    
    def _detect_spike(
        self, 
        documents: List[Dict], 
        dedup_aware: bool = True,
        time_window_hours: int = 6
    ) -> List[Alert]:
        """
        كشف SPIKE: زيادة مفاجئة في الوثائق
        
        Args:
            documents: قائمة المستندات
            dedup_aware: تجاهل التكرار
            time_window_hours: نافذة الوقت للتحليل
            
        Returns:
            قائمة تنبيهات SPIKE
        """
        alerts = []
        
        if not documents:
            return alerts
        
        # تجميع المستندات حسب Bucket زمني
        time_buckets = defaultdict(int)
        unique_sources = defaultdict(set)
        bucket_doc_ids = defaultdict(list)
        
        # Use a deterministic reference time derived from input documents.
        # This avoids flaky behavior when tests/data use "now" captured outside.
        now = None
        try:
            times = [d.get('published_at') for d in documents if d.get('published_at') is not None]
            if times:
                now = max(times)
        except Exception:
            now = None
        if now is None:
            now = datetime.now()
        cutoff_time = now - timedelta(hours=time_window_hours * 2)  # نافذة أوسع للـ baseline
        
        for doc in documents:
            # تجاهل التكرار إذا كان dedup_aware
            if dedup_aware and doc.get('is_duplicate', False):
                continue
            
            doc_time = doc.get('published_at', now)
            if doc_time < cutoff_time:
                continue
            
            # تقريب إلى bucket (6 ساعات)
            bucket_time = doc_time.replace(
                minute=0, 
                second=0, 
                microsecond=0
            )
            bucket_hour = (bucket_time.hour // time_window_hours) * time_window_hours
            bucket_key = bucket_time.replace(hour=bucket_hour)
            
            time_buckets[bucket_key] += 1
            # حفظ sample من document ids للربط في UI (limit للحفاظ على الأداء)
            try:
                doc_id = doc.get('id')
                if doc_id and len(bucket_doc_ids[bucket_key]) < 50:
                    bucket_doc_ids[bucket_key].append(str(doc_id))
            except Exception:
                pass
            
            # جمع المصادر الفريدة
            source = doc.get('source', 'unknown')
            unique_sources[bucket_key].add(source)
        
        if len(time_buckets) < 2:
            return alerts
        
        # حساب Baseline (متوسط آخر 4 buckets)
        sorted_buckets = sorted(time_buckets.keys())
        recent_buckets = sorted_buckets[-4:] if len(sorted_buckets) >= 4 else sorted_buckets[:-1]
        baseline = sum(time_buckets[b] for b in recent_buckets) / len(recent_buckets) if recent_buckets else 0
        
        # حساب Threshold (2x Baseline أو 3x إذا كان Baseline منخفض)
        threshold = baseline * 2.0 if baseline >= 2 else baseline * 3.0
        
        # كشف SPIKE في آخر bucket
        latest_bucket = sorted_buckets[-1]
        latest_count = time_buckets[latest_bucket]
        latest_unique_sources = len(unique_sources[latest_bucket])
        
        if latest_count >= threshold and latest_count > baseline:
            spike_ratio = latest_count / baseline if baseline > 0 else float('inf')
            sample_doc_ids = bucket_doc_ids.get(latest_bucket, [])[:20]
            
            alert = Alert(
                id=f"spike_{latest_bucket.timestamp()}_{datetime.now().timestamp()}",
                event_id="",  # SPIKE قد لا يكون مرتبطاً بحدث محدد
                alert_type='SPIKE',
                level=AlertLevel.TACTICAL,
                severity='HIGH' if spike_ratio >= 3.0 else 'MEDIUM',
                message=f"زيادة مفاجئة في الوثائق: {latest_count} وثيقة في {time_window_hours} ساعات",
                explanation=self._explain_spike(
                    latest_count, 
                    baseline, 
                    spike_ratio, 
                    latest_unique_sources,
                    dedup_aware
                ),
                created_at=datetime.now(),
                metadata={
                    'bucket_time': latest_bucket.isoformat(),
                    'document_count': latest_count,
                    'baseline': baseline,
                    'spike_ratio': spike_ratio,
                    'unique_sources': latest_unique_sources,
                    'dedup_aware': dedup_aware,
                    # additive: provide sample IDs for drill-down (UI)
                    'document_ids': sample_doc_ids,
                }
            )
            alerts.append(alert)
        
        return alerts
    
    def _detect_geo_spread(self, events: List[Dict]) -> List[Alert]:
        """
        كشف GEO-SPREAD: تمدد جغرافي للأحداث
        
        Args:
            events: قائمة الأحداث
            
        Returns:
            قائمة تنبيهات GEO-SPREAD
        """
        alerts = []
        
        if not events:
            return alerts
        
        # تجميع الأحداث حسب الموقع الجغرافي
        location_events = defaultdict(list)
        
        for event in events:
            # استخراج المواقع من metadata
            locations = event.get('geographic_locations', [])
            if not locations:
                # محاولة من metadata
                metadata = event.get('metadata', {})
                if isinstance(metadata, dict):
                    locations = metadata.get('geographic_locations', [])
            
            if locations:
                for loc in locations:
                    if isinstance(loc, dict):
                        loc_name = loc.get('name', '')
                    elif isinstance(loc, str):
                        loc_name = loc
                    else:
                        continue
                    
                    if loc_name:
                        location_events[loc_name].append(event)
        
        # كشف التمدد (3+ مواقع مختلفة في 24 ساعة)
        now = datetime.now()
        recent_events = [
            e for e in events 
            if (now - e.get('first_seen', now)).total_seconds() / 3600 <= 24
        ]
        
        if len(recent_events) >= 3:
            unique_locations = set()
            for event in recent_events:
                locations = event.get('geographic_locations', [])
                if not locations:
                    metadata = event.get('metadata', {})
                    if isinstance(metadata, dict):
                        locations = metadata.get('geographic_locations', [])
                
                for loc in locations:
                    if isinstance(loc, dict):
                        unique_locations.add(loc.get('name', ''))
                    elif isinstance(loc, str):
                        unique_locations.add(loc)
            
            if len(unique_locations) >= 3:
                alert = Alert(
                    id=f"geo_spread_{datetime.now().timestamp()}",
                    event_id=recent_events[0].get('id', ''),
                    alert_type='GEO-SPREAD',
                    level=AlertLevel.OPERATIONAL,
                    severity='HIGH',
                    message=f"تمدد جغرافي: {len(unique_locations)} مواقع مختلفة في 24 ساعة",
                    explanation=self._explain_geo_spread(unique_locations, len(recent_events)),
                    created_at=datetime.now(),
                    metadata={
                        'locations': list(unique_locations),
                        'event_count': len(recent_events),
                        'time_window_hours': 24
                    }
                )
                alerts.append(alert)
        
        return alerts
    
    def _detect_key_actor(self, events: List[Dict]) -> List[Alert]:
        """
        كشف KEY-ACTOR: ظهور جهات حساسة
        
        Args:
            events: قائمة الأحداث
            
        Returns:
            قائمة تنبيهات KEY-ACTOR
        """
        alerts = []
        
        if not events:
            return alerts
        
        # قائمة الجهات الحساسة
        sensitive_actors = {
            'terrorism': ['داعش', 'النصرة', 'القاعدة', 'حزب الله', 'حماس', 'فتح'],
            'governments': ['رئيس', 'وزير', 'وزارة الدفاع', 'وزارة الخارجية', 'الجيش'],
            'countries': ['سوريا', 'العراق', 'لبنان', 'الأردن', 'مصر', 'السعودية', 'إيران', 'تركيا']
        }
        
        # البحث عن الجهات الحساسة في الأحداث
        now = datetime.now()
        recent_events = [
            e for e in events 
            if (now - e.get('first_seen', now)).total_seconds() / 3600 <= 48
        ]
        
        for event in recent_events:
            # استخراج الكيانات
            entities = event.get('entities', [])
            if not entities:
                metadata = event.get('metadata', {})
                if isinstance(metadata, dict):
                    entities = metadata.get('entities', [])
            
            found_actors = []
            actor_types = []
            
            for entity in entities:
                entity_text = ''
                if isinstance(entity, dict):
                    entity_text = entity.get('text', '').lower()
                    entity_label = entity.get('label', '')
                elif isinstance(entity, str):
                    entity_text = entity.lower()
                    entity_label = ''
                
                # البحث في قوائم الجهات الحساسة
                for actor_type, keywords in sensitive_actors.items():
                    for keyword in keywords:
                        if keyword.lower() in entity_text:
                            found_actors.append(entity_text)
                            if actor_type not in actor_types:
                                actor_types.append(actor_type)
                            break
            
            if found_actors:
                # حساب أهمية الحدث
                importance_score = self._calculate_key_actor_importance(
                    event, 
                    found_actors, 
                    actor_types
                )
                
                if importance_score >= 0.6:  # عتبة الأهمية
                    alert = Alert(
                        id=f"key_actor_{event.get('id', '')}_{datetime.now().timestamp()}",
                        event_id=event.get('id', ''),
                        alert_type='KEY-ACTOR',
                        level=AlertLevel.STRATEGIC,
                        severity='CRITICAL' if importance_score >= 0.8 else 'HIGH',
                        message=f"ظهور جهة حساسة: {', '.join(found_actors[:3])}",
                        explanation=self._explain_key_actor(
                            event, 
                            found_actors, 
                            actor_types, 
                            importance_score
                        ),
                        created_at=datetime.now(),
                        metadata={
                            'actors': found_actors,
                            'actor_types': actor_types,
                            'importance_score': importance_score,
                            'event_title': event.get('title', '')
                        }
                    )
                    alerts.append(alert)
        
        return alerts
    
    def _calculate_key_actor_importance(
        self, 
        event: Dict, 
        actors: List[str], 
        actor_types: List[str]
    ) -> float:
        """حساب أهمية ظهور جهة حساسة"""
        importance = 0.0
        
        # عامل عدد الجهات
        importance += min(len(actors) * 0.15, 0.4)
        
        # عامل نوع الجهة
        if 'terrorism' in actor_types:
            importance += 0.3
        elif 'governments' in actor_types:
            importance += 0.2
        elif 'countries' in actor_types:
            importance += 0.1
        
        # عامل عدد المصادر
        source_count = event.get('source_count', 0)
        if source_count >= 5:
            importance += 0.2
        elif source_count >= 3:
            importance += 0.1
        
        # عامل Confidence Score
        confidence = event.get('confidence_score', 0.0)
        importance += confidence * 0.1
        
        return min(importance, 1.0)
    
    def _explain_spike(
        self, 
        count: int, 
        baseline: float, 
        ratio: float, 
        unique_sources: int,
        dedup_aware: bool
    ) -> str:
        """تفسير تنبيه SPIKE"""
        dedup_note = " (بعد استبعاد التكرارات)" if dedup_aware else ""
        return (
            f"تم اكتشاف زيادة مفاجئة في عدد الوثائق: {count} وثيقة في آخر 6 ساعات{dedup_note}. "
            f"هذا يمثل {ratio:.1f}x من المتوسط ({baseline:.1f} وثيقة). "
            f"عدد المصادر الفريدة: {unique_sources}. "
            f"هذا يشير إلى حدث مهم يتطلب اهتماماً فورياً."
        )
    
    def _explain_geo_spread(self, locations: set, event_count: int) -> str:
        """تفسير تنبيه GEO-SPREAD"""
        locations_list = ', '.join(list(locations)[:5])
        return (
            f"تم اكتشاف تمدد جغرافي للأحداث: {len(locations)} مواقع مختلفة في 24 ساعة. "
            f"المواقع: {locations_list}. "
            f"عدد الأحداث: {event_count}. "
            f"هذا يشير إلى انتشار الحدث عبر مناطق متعددة."
        )
    
    def _explain_key_actor(
        self, 
        event: Dict, 
        actors: List[str], 
        actor_types: List[str], 
        importance: float
    ) -> str:
        """تفسير تنبيه KEY-ACTOR"""
        actors_list = ', '.join(actors[:3])
        types_list = ', '.join(actor_types)
        return (
            f"تم اكتشاف ظهور جهة حساسة في الحدث '{event.get('title', '')}': {actors_list}. "
            f"أنواع الجهات: {types_list}. "
            f"درجة الأهمية: {importance:.2f}. "
            f"عدد المصادر: {event.get('source_count', 0)}, "
            f"درجة الثقة: {event.get('confidence_score', 0.0):.2f}. "
            f"هذا يتطلب مراجعة فورية من المحللين."
        )


# Singleton
_early_warning_instance = None


def get_early_warning_system() -> EarlyWarningSystem:
    """الحصول على مثيل Early Warning System (Singleton)"""
    global _early_warning_instance
    if _early_warning_instance is None:
        _early_warning_instance = EarlyWarningSystem()
    return _early_warning_instance
