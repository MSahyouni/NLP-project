"""
Strategic AI Analyst
طبقة التحليل الاستراتيجي - دعم صانع القرار
"""

import logging
from typing import List, Dict, Optional
from datetime import datetime, timedelta
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class StrategicAnalysis:
    """تحليل استراتيجي"""
    what_happening: str  # ما الذي يحدث؟
    why_now: str  # لماذا الآن؟
    what_next: str  # ماذا بعد؟
    scenario_projection: Dict  # Scenario Projection
    context_links: List[Dict]  # ربط بسياق سياسي/اقتصادي
    confidence: float = 0.0
    generated_at: datetime = None
    
    def __post_init__(self):
        if self.generated_at is None:
            self.generated_at = datetime.now()


@dataclass
class ScenarioProjection:
    """إسقاط سيناريو"""
    timeframe: str  # "short_term", "medium_term", "long_term"
    probability: float  # 0.0 - 1.0
    description: str
    key_factors: List[str]
    impact_level: str  # "low", "medium", "high", "critical"


class StrategicAnalyst:
    """محلل استراتيجي مدعوم بالذكاء الاصطناعي"""
    
    def __init__(self):
        """تهيئة المحلل الاستراتيجي"""
        from core.ai.ollama_client import get_ollama_client
        self.ollama_client = get_ollama_client()
        
        # سياق سياسي/اقتصادي (يمكن توسيعه)
        self.context_keywords = {
            'political': [
                'انتخابات', 'حكومة', 'وزير', 'رئيس', 'برلمان',
                'حزب', 'معارضة', 'تحالف', 'اتفاقية',
            ],
            'economic': [
                'اقتصاد', 'سوق', 'استثمار', 'نمو', 'انكماش',
                'عملة', 'بنك', 'ميزانية', 'دين',
            ],
            'security': [
                'أمن', 'عسكري', 'قوات', 'عملية', 'هجوم',
                'دفاع', 'استخبارات', 'تهديد',
            ],
            'social': [
                'احتجاج', 'مظاهرة', 'شعب', 'مجتمع', 'ثقافة',
                'تعليم', 'صحة', 'خدمات',
            ],
        }
        
        logger.info("تم تهيئة Strategic Analyst")
    
    def analyze_event(
        self,
        event: Dict,
        related_events: List[Dict] = None,
        documents: List[Dict] = None
    ) -> StrategicAnalysis:
        """
        تحليل استراتيجي للحدث
        
        Args:
            event: الحدث المراد تحليله
            related_events: أحداث مرتبطة (اختياري)
            documents: مستندات مرتبطة (اختياري)
            
        Returns:
            تحليل استراتيجي
        """
        # 1. ما الذي يحدث؟
        what_happening = self._analyze_what_happening(event, documents)
        
        # 2. لماذا الآن؟
        why_now = self._analyze_why_now(event, related_events)
        
        # 3. ماذا بعد؟
        what_next = self._analyze_what_next(event, related_events)
        
        # 4. Scenario Projection
        scenario_projection = self._project_scenarios(event, related_events)
        
        # 5. ربط بسياق سياسي/اقتصادي
        context_links = self._link_to_context(event, documents)
        
        # حساب الثقة
        confidence = self._calculate_analysis_confidence(
            event, related_events, documents
        )
        
        return StrategicAnalysis(
            what_happening=what_happening,
            why_now=why_now,
            what_next=what_next,
            scenario_projection=scenario_projection,
            context_links=context_links,
            confidence=confidence,
        )
    
    def _analyze_what_happening(
        self,
        event: Dict,
        documents: List[Dict] = None
    ) -> str:
        """تحليل: ما الذي يحدث؟"""
        # استخدام AI إذا كان متاحاً
        if self.ollama_client and documents:
            try:
                # بناء prompt
                event_summary = f"الحدث: {event.get('title', '')}\n"
                event_summary += f"الوصف: {event.get('description', '')}\n"
                event_summary += f"عدد المصادر: {event.get('source_count', 0)}\n"
                
                # إضافة معلومات من المستندات
                doc_summaries = []
                for doc in documents[:5]:  # أول 5 مستندات
                    doc_summaries.append(f"- {doc.get('title', '')}")
                
                prompt = f"""
                تحليل استخباراتي: ما الذي يحدث؟
                
                {event_summary}
                
                المستندات المرتبطة:
                {chr(10).join(doc_summaries)}
                
                قدم تحليلاً مختصراً (3-4 جمل) يوضح ما الذي يحدث في هذا الحدث.
                """
                
                response = self.ollama_client.generate(
                    prompt=prompt,
                    max_tokens=200,
                    temperature=0.7
                )
                
                if response:
                    return response.strip()
            except Exception as e:
                logger.error(f"خطأ في AI analysis: {e}")
        
        # Fallback: تحليل بسيط
        return (
            f"حدث من فئة '{event.get('category', 'UNKNOWN')}' "
            f"مع {event.get('source_count', 0)} مصدر. "
            f"درجة الثقة: {event.get('confidence_score', 0.0):.2f}."
        )
    
    def _analyze_why_now(
        self,
        event: Dict,
        related_events: List[Dict] = None
    ) -> str:
        """تحليل: لماذا الآن؟"""
        # استخدام AI
        if self.ollama_client:
            try:
                event_info = f"الحدث: {event.get('title', '')}\n"
                event_info += f"وقت الظهور: {event.get('first_seen', datetime.now())}\n"
                
                if related_events:
                    event_info += f"\nأحداث مرتبطة: {len(related_events)}\n"
                    for rel_event in related_events[:3]:
                        event_info += f"- {rel_event.get('title', '')}\n"
                
                prompt = f"""
                تحليل استخباراتي: لماذا يحدث هذا الآن؟
                
                {event_info}
                
                قدم تحليلاً مختصراً (2-3 جمل) يوضح السياق الزمني والظروف التي أدت إلى هذا الحدث.
                """
                
                response = self.ollama_client.generate(
                    prompt=prompt,
                    max_tokens=150,
                    temperature=0.7
                )
                
                if response:
                    return response.strip()
            except Exception as e:
                logger.error(f"خطأ في AI analysis: {e}")
        
        # Fallback
        return "يتطلب تحليل أعمق للسياق الزمني."
    
    def _analyze_what_next(
        self,
        event: Dict,
        related_events: List[Dict] = None
    ) -> str:
        """تحليل: ماذا بعد؟"""
        # استخدام AI
        if self.ollama_client:
            try:
                event_info = f"الحدث: {event.get('title', '')}\n"
                event_info += f"الحالة: {event.get('status', 'UNKNOWN')}\n"
                event_info += f"درجة الثقة: {event.get('confidence_score', 0.0):.2f}\n"
                
                prompt = f"""
                تحليل استخباراتي: ماذا بعد؟
                
                {event_info}
                
                قدم توقعات مختصرة (2-3 جمل) حول التطورات المحتملة القادمة.
                """
                
                response = self.ollama_client.generate(
                    prompt=prompt,
                    max_tokens=150,
                    temperature=0.7
                )
                
                if response:
                    return response.strip()
            except Exception as e:
                logger.error(f"خطأ في AI analysis: {e}")
        
        # Fallback
        return "يتطلب مراقبة مستمرة لتحديد التطورات."
    
    def _project_scenarios(
        self,
        event: Dict,
        related_events: List[Dict] = None
    ) -> Dict:
        """
        إسقاط السيناريوهات (Short-term)
        
        Args:
            event: الحدث
            related_events: أحداث مرتبطة
            
        Returns:
            Dict يحتوي على سيناريوهات
        """
        scenarios = {
            'short_term': [],  # 1-7 أيام
            'medium_term': [],  # 1-4 أسابيع
            'long_term': [],  # 1-3 أشهر
        }
        
        # تحليل بسيط للسيناريوهات
        source_count = event.get('source_count', 0)
        confidence = event.get('confidence_score', 0.0)
        
        # Short-term scenarios
        if source_count >= 3 and confidence >= 0.7:
            scenarios['short_term'].append({
                'description': 'استمرار التغطية الإعلامية',
                'probability': 0.8,
                'impact': 'medium',
            })
        
        if related_events and len(related_events) >= 2:
            scenarios['short_term'].append({
                'description': 'ظهور أحداث مرتبطة',
                'probability': 0.6,
                'impact': 'high',
            })
        
        return scenarios
    
    def _link_to_context(
        self,
        event: Dict,
        documents: List[Dict] = None
    ) -> List[Dict]:
        """
        ربط الأحداث بسياق سياسي/اقتصادي
        
        Args:
            event: الحدث
            documents: المستندات
            
        Returns:
            قائمة روابط السياق
        """
        links = []
        
        # تحليل النص للبحث عن كلمات مفتاحية
        event_text = f"{event.get('title', '')} {event.get('description', '')}"
        
        for context_type, keywords in self.context_keywords.items():
            matches = [kw for kw in keywords if kw in event_text]
            if matches:
                links.append({
                    'context_type': context_type,
                    'keywords': matches,
                    'relevance': len(matches) / len(keywords),
                })
        
        return links
    
    def _calculate_analysis_confidence(
        self,
        event: Dict,
        related_events: List[Dict] = None,
        documents: List[Dict] = None
    ) -> float:
        """حساب ثقة التحليل"""
        confidence = 0.5  # أساسي
        
        # زيادة الثقة بناءً على عدد المصادر
        source_count = event.get('source_count', 0)
        if source_count >= 3:
            confidence += 0.2
        elif source_count >= 2:
            confidence += 0.1
        
        # زيادة الثقة بناءً على الأحداث المرتبطة
        if related_events and len(related_events) >= 2:
            confidence += 0.15
        
        # زيادة الثقة بناءً على المستندات
        if documents and len(documents) >= 5:
            confidence += 0.15
        
        return min(confidence, 1.0)


# Singleton
_strategic_analyst_instance = None


def get_strategic_analyst() -> StrategicAnalyst:
    """الحصول على مثيل Strategic Analyst (Singleton)"""
    global _strategic_analyst_instance
    if _strategic_analyst_instance is None:
        _strategic_analyst_instance = StrategicAnalyst()
    return _strategic_analyst_instance
