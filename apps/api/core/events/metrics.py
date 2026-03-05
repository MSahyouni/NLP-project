"""
Early Warning Metrics
مقاييس نظام الإنذار المبكر
"""

import logging
from typing import List, Dict, Optional
from datetime import datetime, timedelta
from collections import defaultdict
from dataclasses import dataclass, field
from sqlalchemy.orm import Session
from sqlalchemy import func

from core.storage.database import (
    get_database_engine,
    get_session_factory,
    AIOutput,
    Event,
    Document,
    EventDocument
)
from configs.settings import settings

logger = logging.getLogger(__name__)


@dataclass
class AlertMetrics:
    """مقاييس التنبيهات"""
    total_alerts: int = 0
    confirmed_alerts: int = 0
    rejected_alerts: int = 0
    false_positives: int = 0
    true_positives: int = 0
    precision: float = 0.0
    recall: float = 0.0
    false_positive_rate: float = 0.0
    avg_detection_latency_seconds: float = 0.0
    alert_confirmation_rate: float = 0.0
    
    def calculate_metrics(self):
        """حساب المقاييس"""
        # Precision = True Positives / (True Positives + False Positives)
        if (self.true_positives + self.false_positives) > 0:
            self.precision = self.true_positives / (self.true_positives + self.false_positives)
        
        # Recall = True Positives / (True Positives + False Negatives)
        # Note: False Negatives غير متاح حالياً
        # self.recall = self.true_positives / (self.true_positives + self.false_negatives)
        
        # False Positive Rate = False Positives / (False Positives + True Negatives)
        # Note: True Negatives غير متاح حالياً
        
        # Alert Confirmation Rate = Confirmed / Total
        if self.total_alerts > 0:
            self.alert_confirmation_rate = self.confirmed_alerts / self.total_alerts


class EarlyWarningMetrics:
    """مدير مقاييس نظام الإنذار المبكر"""
    
    def __init__(self):
        """تهيئة مدير المقاييس"""
        self.alert_history: List[Dict] = []
        self.confirmation_history: List[Dict] = []
        
    def record_alert(
        self,
        alert_id: str,
        alert_type: str,
        event_id: str,
        detection_time: datetime,
        event_first_seen: Optional[datetime] = None
    ):
        """
        تسجيل تنبيه جديد
        
        Args:
            alert_id: معرف التنبيه
            alert_type: نوع التنبيه
            event_id: معرف الحدث
            detection_time: وقت الكشف
            event_first_seen: وقت أول ظهور الحدث
        """
        alert_record = {
            'alert_id': alert_id,
            'alert_type': alert_type,
            'event_id': event_id,
            'detection_time': detection_time,
            'event_first_seen': event_first_seen,
            'confirmed': False,
            'rejected': False,
            'confirmation_time': None,
            'is_false_positive': False
        }
        
        # حساب Detection Latency
        if event_first_seen:
            latency = (detection_time - event_first_seen).total_seconds()
            alert_record['detection_latency_seconds'] = latency
        else:
            alert_record['detection_latency_seconds'] = None
        
        self.alert_history.append(alert_record)
        
        logger.debug(f"📊 تم تسجيل تنبيه: {alert_id} ({alert_type})")
    
    def confirm_alert(
        self,
        alert_id: str,
        confirmation_time: datetime,
        is_false_positive: bool = False
    ):
        """
        تأكيد تنبيه
        
        Args:
            alert_id: معرف التنبيه
            confirmation_time: وقت التأكيد
            is_false_positive: هل هو False Positive؟
        """
        for alert in self.alert_history:
            if alert['alert_id'] == alert_id:
                alert['confirmed'] = True
                alert['confirmation_time'] = confirmation_time
                alert['is_false_positive'] = is_false_positive
                
                self.confirmation_history.append({
                    'alert_id': alert_id,
                    'confirmed': True,
                    'is_false_positive': is_false_positive,
                    'confirmation_time': confirmation_time
                })
                
                logger.debug(f"✅ تم تأكيد التنبيه: {alert_id} (False Positive: {is_false_positive})")
                return
        
        logger.warning(f"⚠️  تنبيه غير موجود: {alert_id}")
    
    def reject_alert(
        self,
        alert_id: str,
        rejection_time: datetime
    ):
        """
        رفض تنبيه
        
        Args:
            alert_id: معرف التنبيه
            rejection_time: وقت الرفض
        """
        for alert in self.alert_history:
            if alert['alert_id'] == alert_id:
                alert['rejected'] = True
                alert['confirmation_time'] = rejection_time
                alert['is_false_positive'] = True  # رفض = False Positive
                
                self.confirmation_history.append({
                    'alert_id': alert_id,
                    'confirmed': False,
                    'is_false_positive': True,
                    'confirmation_time': rejection_time
                })
                
                logger.debug(f"❌ تم رفض التنبيه: {alert_id}")
                return
        
        logger.warning(f"⚠️  تنبيه غير موجود: {alert_id}")
    
    def get_metrics(
        self,
        time_window_hours: Optional[int] = None,
        alert_type: Optional[str] = None
    ) -> AlertMetrics:
        """
        الحصول على المقاييس
        
        Args:
            time_window_hours: نافذة الوقت (None = جميع التنبيهات)
            alert_type: نوع التنبيه (None = جميع الأنواع)
            
        Returns:
            AlertMetrics object
        """
        # تصفية التنبيهات
        filtered_alerts = self.alert_history
        
        if time_window_hours:
            cutoff_time = datetime.now() - timedelta(hours=time_window_hours)
            filtered_alerts = [
                a for a in filtered_alerts 
                if a['detection_time'] >= cutoff_time
            ]
        
        if alert_type:
            filtered_alerts = [
                a for a in filtered_alerts 
                if a['alert_type'] == alert_type
            ]
        
        # حساب المقاييس
        metrics = AlertMetrics()
        metrics.total_alerts = len(filtered_alerts)
        
        for alert in filtered_alerts:
            if alert['confirmed']:
                metrics.confirmed_alerts += 1
                if not alert['is_false_positive']:
                    metrics.true_positives += 1
                else:
                    metrics.false_positives += 1
            elif alert['rejected']:
                metrics.rejected_alerts += 1
                metrics.false_positives += 1
        
        # حساب Detection Latency
        latencies = [
            a['detection_latency_seconds'] 
            for a in filtered_alerts 
            if a['detection_latency_seconds'] is not None
        ]
        if latencies:
            metrics.avg_detection_latency_seconds = sum(latencies) / len(latencies)
        
        # حساب المقاييس النهائية
        metrics.calculate_metrics()
        
        return metrics
    
    def get_metrics_by_type(self, time_window_hours: Optional[int] = None) -> Dict[str, AlertMetrics]:
        """
        الحصول على المقاييس حسب نوع التنبيه
        
        Args:
            time_window_hours: نافذة الوقت
            
        Returns:
            Dictionary of AlertMetrics by alert type
        """
        alert_types = set(a['alert_type'] for a in self.alert_history)
        metrics_by_type = {}
        
        for alert_type in alert_types:
            metrics_by_type[alert_type] = self.get_metrics(
                time_window_hours=time_window_hours,
                alert_type=alert_type
            )
        
        return metrics_by_type
    
    def get_detection_latency_stats(
        self,
        time_window_hours: Optional[int] = None
    ) -> Dict[str, float]:
        """
        الحصول على إحصائيات Detection Latency
        
        Args:
            time_window_hours: نافذة الوقت
            
        Returns:
            Dictionary with latency statistics
        """
        filtered_alerts = self.alert_history
        
        if time_window_hours:
            cutoff_time = datetime.now() - timedelta(hours=time_window_hours)
            filtered_alerts = [
                a for a in filtered_alerts 
                if a['detection_time'] >= cutoff_time
            ]
        
        latencies = [
            a['detection_latency_seconds'] 
            for a in filtered_alerts 
            if a['detection_latency_seconds'] is not None
        ]
        
        if not latencies:
            return {
                'min': 0.0,
                'max': 0.0,
                'avg': 0.0,
                'p50': 0.0,
                'p95': 0.0,
                'p99': 0.0
            }
        
        sorted_latencies = sorted(latencies)
        n = len(sorted_latencies)
        
        return {
            'min': min(latencies),
            'max': max(latencies),
            'avg': sum(latencies) / n,
            'p50': sorted_latencies[int(n * 0.50)],
            'p95': sorted_latencies[int(n * 0.95)] if n > 1 else sorted_latencies[0],
            'p99': sorted_latencies[int(n * 0.99)] if n > 1 else sorted_latencies[0]
        }


# ============================================
# AI Quality Metrics
# ============================================

class AIQualityMetrics:
    """مقاييس جودة AI"""
    
    def __init__(self):
        """تهيئة AI Quality Metrics"""
        self.engine = get_database_engine(settings.DATABASE_URL)
        self.Session = get_session_factory(self.engine)
    
    def evaluate_ai_output(
        self,
        output_id: str
    ) -> Dict:
        """
        تقييم جودة AI Output
        
        Args:
            output_id: معرف AI Output
        
        Returns:
            Dictionary مع مقاييس الجودة
        """
        session = self.Session()
        try:
            output = session.query(AIOutput).filter(AIOutput.id == output_id).first()
            if not output:
                return {}
            
            metrics = {
                "output_id": output_id,
                "task": output.task,
                "object_type": output.object_type,
                "object_id": output.object_id
            }
            
            # 1. Hallucination Flags (مبسط - يمكن تحسينه)
            metrics["hallucination_flags"] = self._check_hallucination(output, session)
            
            # 2. Evidence Coverage
            metrics["evidence_coverage"] = self._calculate_evidence_coverage(output, session)
            
            # 3. Consistency (مقارنة مع outputs سابقة لنفس الكائن)
            metrics["consistency"] = self._check_consistency(output, session)
            
            # 4. Readability
            metrics["readability"] = self._calculate_readability(output)
            
            # 5. Confidence Score
            metrics["confidence"] = output.confidence or 0.0
            
            # Overall Quality Score
            metrics["overall_quality"] = self._calculate_overall_quality(metrics)
            
            return metrics
            
        except Exception as e:
            logger.error(f"❌ خطأ في evaluate_ai_output: {e}")
            return {}
        finally:
            session.close()
    
    def _check_hallucination(self, output: AIOutput, session: Session) -> Dict:
        """
        فحص Hallucination (مبسط)
        
        Returns:
            Dict with hallucination flags
        """
        # يمكن تحسينه لاحقاً باستخدام fact-checking أو cross-reference
        output_json = output.output_json or {}
        
        # فحص بسيط: إذا كان confidence منخفض جداً
        confidence = output.confidence or 0.0
        low_confidence = confidence < 0.3
        
        # فحص: إذا كان هناك caveats كثيرة
        caveats = output_json.get("caveats", [])
        many_caveats = len(caveats) >= 3
        
        return {
            "low_confidence": low_confidence,
            "many_caveats": many_caveats,
            "has_hallucination_risk": low_confidence or many_caveats
        }
    
    def _calculate_evidence_coverage(self, output: AIOutput, session: Session) -> Dict:
        """
        حساب Evidence Coverage (% من الادعاءات مرتبطة بـ doc_id)
        مع Claim Extraction (بسيط: عدّ الجمل كـ claims)
        
        Returns:
            Dict with evidence coverage metrics
        """
        output_json = output.output_json or {}
        evidence = output_json.get("evidence", [])
        
        # Claim Extraction (بسيط): عدّ الجمل في النص الرئيسي
        claims = []
        if "what_happened" in output_json:
            # تقسيم إلى جمل
            sentences = output_json["what_happened"].split('.')
            claims.extend([s.strip() for s in sentences if s.strip()])
        if "executive_summary" in output_json:
            sentences = output_json["executive_summary"].split('.')
            claims.extend([s.strip() for s in sentences if s.strip()])
        if "why_it_matters" in output_json:
            sentences = output_json["why_it_matters"].split('.')
            claims.extend([s.strip() for s in sentences if s.strip()])
        
        total_claims = len(claims)
        
        # جلب الوثائق المرتبطة بالكائن
        total_docs = 0
        if output.object_type == "event":
            event_docs = (
                session.query(Document)
                .join(EventDocument)
                .filter(EventDocument.event_id == output.object_id)
                .all()
            )
            total_docs = len(event_docs)
        
        # حساب Evidence Coverage
        evidence_doc_ids = [e.get("doc_id") for e in evidence if isinstance(e, dict) and e.get("doc_id")]
        unique_evidence_doc_ids = set(evidence_doc_ids)
        
        # Coverage: نسبة الجمل المغطاة (الجملة مغطاة إذا كان في evidence doc_id)
        # بسيط: إذا كان هناك evidence، نعتبر أن الجمل مغطاة
        if total_claims > 0 and len(unique_evidence_doc_ids) > 0:
            # تقدير: كل doc_id يغطي نسبة من الجمل
            coverage_per_claim = len(unique_evidence_doc_ids) / total_claims if total_claims > 0 else 0.0
            coverage_percentage = min(100.0, coverage_per_claim * 100)
        else:
            coverage_percentage = 0.0
        
        # Document Coverage: نسبة الوثائق المرتبطة
        doc_coverage = (len(unique_evidence_doc_ids) / total_docs * 100) if total_docs > 0 else 0.0
        
        return {
            "total_claims": total_claims,
            "evidence_count": len(evidence),
            "evidence_with_doc_ids": len(evidence_doc_ids),
            "unique_evidence_doc_ids": len(unique_evidence_doc_ids),
            "total_documents": total_docs,
            "coverage_percentage": round(coverage_percentage, 2),  # Claim coverage
            "document_coverage_percentage": round(doc_coverage, 2)  # Document coverage
        }
    
    def _check_consistency(self, output: AIOutput, session: Session) -> Dict:
        """
        فحص Consistency (نفس الحدث عبر الزمن)
        مع تعريف المرجع: آخر 3 outputs أو آخر approved
        
        Returns:
            Dict with consistency metrics
        """
        # 1. محاولة جلب آخر approved output أولاً
        from core.storage.database import AIReview
        
        approved_output = session.query(AIOutput).join(
            AIReview, AIReview.output_id == AIOutput.id
        ).filter(
            AIOutput.object_type == output.object_type,
            AIOutput.object_id == output.object_id,
            AIOutput.task == output.task,
            AIOutput.id != output.id,
            AIReview.decision == 'approve'
        ).order_by(AIReview.created_at.desc()).first()
        
        # 2. إذا لم يوجد approved، جلب آخر 3 active outputs
        if not approved_output:
            previous_outputs = session.query(AIOutput).filter(
                AIOutput.object_type == output.object_type,
                AIOutput.object_id == output.object_id,
                AIOutput.task == output.task,
                AIOutput.id != output.id,
                AIOutput.status == 'active'
            ).order_by(AIOutput.created_at.desc()).limit(3).all()
        else:
            previous_outputs = [approved_output]
        
        if not previous_outputs:
            return {
                "has_previous_outputs": False,
                "consistency_score": 1.0,
                "reference_type": "none",
                "message": "لا توجد outputs سابقة للمقارنة"
            }
        
        # مقارنة بسيطة (يمكن تحسينه)
        current_summary = str(output.output_json.get("what_happened", "") or output.output_json.get("executive_summary", ""))
        previous_summaries = [
            str(prev.output_json.get("what_happened", "") or prev.output_json.get("executive_summary", ""))
            for prev in previous_outputs
        ]
        
        # حساب similarity بسيط (word overlap)
        current_words = set(current_summary.lower().split())
        consistency_scores = []
        for prev_summary in previous_summaries:
            prev_words = set(prev_summary.lower().split())
            if current_words and prev_words:
                overlap = len(current_words & prev_words) / len(current_words | prev_words)
                consistency_scores.append(overlap)
        
        avg_consistency = sum(consistency_scores) / len(consistency_scores) if consistency_scores else 0.0
        
        return {
            "has_previous_outputs": True,
            "previous_outputs_count": len(previous_outputs),
            "reference_type": "approved" if approved_output else "last_3_active",
            "consistency_score": round(avg_consistency, 3),
            "is_consistent": avg_consistency >= 0.5
        }
    
    def _calculate_readability(self, output: AIOutput) -> Dict:
        """
        حساب Readability (طول/وضوح)
        
        Returns:
            Dict with readability metrics
        """
        output_json = output.output_json or {}
        
        # استخراج النصوص
        texts = []
        if "what_happened" in output_json:
            texts.append(str(output_json["what_happened"]))
        if "executive_summary" in output_json:
            texts.append(str(output_json["executive_summary"]))
        if "why_it_matters" in output_json:
            texts.append(str(output_json["why_it_matters"]))
        
        total_length = sum(len(t) for t in texts)
        avg_length = total_length / len(texts) if texts else 0
        
        # Readability score (مبسط)
        # طول معقول: 100-500 حرف
        if 100 <= avg_length <= 500:
            readability_score = 1.0
        elif avg_length < 100:
            readability_score = 0.7  # قصير جداً
        elif avg_length > 500:
            readability_score = 0.8  # طويل
        else:
            readability_score = 0.5
        
        return {
            "total_length": total_length,
            "avg_length": round(avg_length, 2),
            "readability_score": round(readability_score, 2),
            "is_readable": readability_score >= 0.7
        }
    
    def _calculate_overall_quality(self, metrics: Dict) -> float:
        """
        حساب Overall Quality Score
        
        Args:
            metrics: Dictionary مع جميع المقاييس
        
        Returns:
            Overall quality score (0.0 - 1.0)
        """
        # وزن المقاييس
        weights = {
            "hallucination": 0.3,
            "evidence_coverage": 0.25,
            "consistency": 0.2,
            "readability": 0.15,
            "confidence": 0.1
        }
        
        score = 0.0
        
        # Hallucination (inverse - كلما قل risk كلما زادت النقاط)
        hallucination = metrics.get("hallucination_flags", {})
        if not hallucination.get("has_hallucination_risk", False):
            score += weights["hallucination"]
        else:
            score += weights["hallucination"] * 0.5
        
        # Evidence Coverage
        coverage = metrics.get("evidence_coverage", {})
        coverage_pct = coverage.get("coverage_percentage", 0) / 100.0
        score += weights["evidence_coverage"] * coverage_pct
        
        # Consistency
        consistency = metrics.get("consistency", {})
        consistency_score = consistency.get("consistency_score", 0.0)
        score += weights["consistency"] * consistency_score
        
        # Readability
        readability = metrics.get("readability", {})
        readability_score = readability.get("readability_score", 0.0)
        score += weights["readability"] * readability_score
        
        # Confidence
        confidence = metrics.get("confidence", 0.0) / 100.0 if isinstance(metrics.get("confidence"), (int, float)) else 0.0
        score += weights["confidence"] * confidence
        
        return round(score, 3)
    
    def get_quality_stats(
        self,
        task: Optional[str] = None,
        hours: int = 24
    ) -> Dict:
        """
        الحصول على إحصائيات الجودة
        
        Args:
            task: نوع المهمة (None = جميع المهام)
            hours: عدد الساعات
        
        Returns:
            Dictionary مع إحصائيات الجودة
        """
        session = self.Session()
        try:
            now = datetime.now()
            start_time = now - timedelta(hours=hours)
            
            query = session.query(AIOutput).filter(
                AIOutput.created_at >= start_time,
                AIOutput.status == 'active'
            )
            
            if task:
                query = query.filter(AIOutput.task == task)
            
            outputs = query.all()
            
            if not outputs:
                return {
                    "total_outputs": 0,
                    "avg_quality": 0.0,
                    "avg_confidence": 0.0,
                    "by_task": {}
                }
            
            # تقييم كل output
            quality_scores = []
            confidence_scores = []
            by_task = defaultdict(list)
            
            for output in outputs:
                metrics = self.evaluate_ai_output(output.id)
                quality = metrics.get("overall_quality", 0.0)
                confidence = metrics.get("confidence", 0.0)
                
                quality_scores.append(quality)
                confidence_scores.append(confidence)
                by_task[output.task].append(quality)
            
            avg_quality = sum(quality_scores) / len(quality_scores) if quality_scores else 0.0
            avg_confidence = sum(confidence_scores) / len(confidence_scores) if confidence_scores else 0.0
            
            by_task_avg = {
                task_name: sum(scores) / len(scores) if scores else 0.0
                for task_name, scores in by_task.items()
            }
            
            return {
                "total_outputs": len(outputs),
                "avg_quality": round(avg_quality, 3),
                "avg_confidence": round(avg_confidence, 2),
                "by_task": {
                    task_name: round(avg_score, 3)
                    for task_name, avg_score in by_task_avg.items()
                },
                "period_hours": hours
            }
            
        except Exception as e:
            logger.error(f"❌ خطأ في get_quality_stats: {e}")
            return {}
        finally:
            session.close()


# Singleton
_metrics_instance = None
_ai_quality_metrics_instance = None


def get_early_warning_metrics() -> EarlyWarningMetrics:
    """الحصول على Early Warning Metrics (Singleton)"""
    global _metrics_instance
    if _metrics_instance is None:
        _metrics_instance = EarlyWarningMetrics()
    return _metrics_instance


def get_ai_quality_metrics() -> AIQualityMetrics:
    """الحصول على AI Quality Metrics (Singleton)"""
    global _ai_quality_metrics_instance
    if _ai_quality_metrics_instance is None:
        _ai_quality_metrics_instance = AIQualityMetrics()
    return _ai_quality_metrics_instance
