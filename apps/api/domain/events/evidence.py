"""
Evidence Linking System
نظام ربط الأدلة بالأحداث
"""

import logging
from typing import List, Dict, Optional, Tuple
from datetime import datetime
from dataclasses import dataclass
from sqlalchemy.orm import Session

from core.storage.database import (
    Document, Event, EventDocument,
    get_database_engine, get_session_factory
)
from core.storage.models import Document as DocumentModel, Event as EventModel
from configs.settings import settings

logger = logging.getLogger(__name__)


def _relevance_score_ai(
    document: DocumentModel,
    event: EventModel
) -> Optional[Tuple[float, str]]:
    """
    استدعاء AI لتقدير درجة صلة المستند بالحدث (0–1) وتفسير قصير.
    يُستخدم اختيارياً عند تفعيل AI_EVIDENCE_RELEVANCE_USE_AI.
    Returns:
        (score, rationale) أو None عند الفشل
    """
    try:
        from pydantic import BaseModel, Field
        from core.ai import get_ai_cfg
        from core.ai.client import AIClient, AIError

        class RelevanceOutput(BaseModel):
            relevance: float = Field(0.5, ge=0.0, le=1.0)
            rationale: str = ""

        doc_snippet = ((document.title or "") + "\n" + (document.content or "")[:1500]).strip()
        event_text = (event.title or "") + "\n" + (event.description or "")[:500]

        cfg = get_ai_cfg(settings)
        client = AIClient(cfg)
        system = (
            "أنت مساعد لتقييم صلة المستند بالحدث. أعد JSON فقط.\n"
            "البنية: {\"relevance\": 0.0-1.0, \"rationale\": \"سبب قصير بالعربية\"}\n"
            "relevance=درجة الصلة (1 = مرتبط مباشرة، 0 = غير مرتبط)."
        )
        user = f"الحدث:\n{event_text[:1000]}\n\nالمستند:\n{doc_snippet[:2000]}\n\nأعد درجة الصلة وسبباً قصيراً."
        out = client.generate_json(system=system, user=user, out_model=RelevanceOutput)
        if out and getattr(out, "relevance", None) is not None:
            score = float(getattr(out, "relevance", 0.5))
            rationale = getattr(out, "rationale", "") or ""
            return (min(1.0, max(0.0, score)), rationale)
    except (AIError, Exception) as e:
        logger.debug("Evidence relevance AI failed: %s", e)
    return None


@dataclass
class EvidenceScore:
    """نقاط الأدلة"""
    relevance_score: float  # 0.0 - 1.0
    temporal_score: float  # 0.0 - 1.0
    source_trust_score: float  # 0.0 - 1.0
    entity_match_score: float  # 0.0 - 1.0
    overall_score: float  # 0.0 - 1.0
    
    def __post_init__(self):
        """حساب النقاط الإجمالية"""
        # المتوسط المرجح
        self.overall_score = (
            self.relevance_score * 0.4 +
            self.temporal_score * 0.2 +
            self.source_trust_score * 0.2 +
            self.entity_match_score * 0.2
        )


class EvidenceLinker:
    """ربط الأدلة بالأحداث"""
    
    def __init__(self):
        """تهيئة Evidence Linker"""
        self.engine = get_database_engine(settings.DATABASE_URL)
        self.Session = get_session_factory(self.engine)
    
    def calculate_relevance_score(
        self,
        document: DocumentModel,
        event: EventModel
    ) -> float:
        """
        حساب درجة الصلة بين المستند والحدث.
        عند تفعيل AI_EVIDENCE_RELEVANCE_USE_AI يُستدعى AI ثم تُدمج نتيجته مع الحساب الإرشادي.
        """
        # 1. تشابه العنوان
        title_similarity = self._calculate_text_similarity(
            document.title,
            event.title
        )
        # 2. تشابه المحتوى
        content_similarity = self._calculate_text_similarity(
            document.content[:500],
            event.description[:500] if event.description else ""
        )
        # 3. تشابه الكلمات المفتاحية
        keywords_match = self._calculate_keywords_match(
            document,
            event
        )
        rule_relevance = (
            title_similarity * 0.4 +
            content_similarity * 0.4 +
            keywords_match * 0.2
        )
        rule_relevance = min(1.0, max(0.0, rule_relevance))

        try:
            from core.ai.feature_flags import get_ai_feature_enabled
            use_ai = get_ai_feature_enabled("evidence_relevance")
        except Exception:
            use_ai = getattr(settings, "AI_EVIDENCE_RELEVANCE_USE_AI", False)
        if use_ai:
            ai_result = _relevance_score_ai(document, event)
            if ai_result is not None:
                ai_score, rationale = ai_result
                if rationale:
                    logger.debug("Evidence relevance AI rationale: %s", rationale[:200])
                w_ai = getattr(settings, "AI_EVIDENCE_RELEVANCE_AI_WEIGHT", 0.6)
                w_rule = getattr(settings, "AI_EVIDENCE_RELEVANCE_RULE_WEIGHT", 0.4)
                relevance = w_ai * ai_score + w_rule * rule_relevance
                return min(1.0, max(0.0, relevance))

        return rule_relevance
    
    def calculate_temporal_score(
        self,
        document: DocumentModel,
        event: EventModel
    ) -> float:
        """
        حساب درجة الصلة الزمنية
        
        Args:
            document: المستند
            event: الحدث
            
        Returns:
            درجة الصلة الزمنية (0.0 - 1.0)
        """
        # الفرق الزمني بالساعات
        time_diff = abs(
            (document.published_at - event.first_seen).total_seconds()
        ) / 3600
        
        # الأقرب زمنياً = أعلى درجة
        if time_diff <= 1:  # نفس الساعة
            return 1.0
        elif time_diff <= 6:  # نفس اليوم
            return 0.9
        elif time_diff <= 24:  # 24 ساعة
            return 0.7
        elif time_diff <= 72:  # 3 أيام
            return 0.5
        elif time_diff <= 168:  # أسبوع
            return 0.3
        else:
            return 0.1
    
    def calculate_entity_match_score(
        self,
        document: DocumentModel,
        event: EventModel
    ) -> float:
        """
        حساب درجة تطابق الكيانات
        
        Args:
            document: المستند
            event: الحدث
            
        Returns:
            درجة التطابق (0.0 - 1.0)
        """
        # استخراج الكيانات من المستند (من metadata)
        doc_entities = set(
            document.metadata.get('entities', [])
            if isinstance(document.metadata, dict)
            else []
        )
        
        # استخراج الكيانات من الحدث
        event_entities = set(event.entities) if event.entities else set()
        
        if not doc_entities and not event_entities:
            return 0.5  # لا توجد كيانات = درجة متوسطة
        
        if not doc_entities or not event_entities:
            return 0.0
        
        # حساب Jaccard Similarity للكيانات
        intersection = doc_entities.intersection(event_entities)
        union = doc_entities.union(event_entities)
        
        if not union:
            return 0.0
        
        return len(intersection) / len(union)
    
    def calculate_evidence_score(
        self,
        document: DocumentModel,
        event: EventModel,
        source_trust_score: float = 0.5
    ) -> EvidenceScore:
        """
        حساب نقاط الأدلة الكاملة
        
        Args:
            document: المستند
            event: الحدث
            source_trust_score: Trust Score للمصدر
            
        Returns:
            EvidenceScore object
        """
        relevance_score = self.calculate_relevance_score(document, event)
        temporal_score = self.calculate_temporal_score(document, event)
        entity_match_score = self.calculate_entity_match_score(document, event)
        
        evidence_score = EvidenceScore(
            relevance_score=relevance_score,
            temporal_score=temporal_score,
            source_trust_score=source_trust_score,
            entity_match_score=entity_match_score,
            overall_score=0.0  # سيتم حسابه في __post_init__
        )
        
        return evidence_score
    
    def link_document_to_event(
        self,
        document_id: str,
        event_id: str,
        relevance_score: Optional[float] = None,
        auto_calculate: bool = True
    ) -> bool:
        """
        ربط مستند بحدث
        
        Args:
            document_id: معرف المستند
            event_id: معرف الحدث
            relevance_score: درجة الصلة (إذا لم يتم توفيره، سيتم حسابها)
            auto_calculate: حساب النقاط تلقائياً
            
        Returns:
            True إذا نجح، False خلاف ذلك
        """
        session = self.Session()
        try:
            # التحقق من وجود المستند والحدث
            document = session.query(Document).filter(
                Document.id == document_id
            ).first()
            
            event = session.query(Event).filter(
                Event.id == event_id
            ).first()
            
            if not document or not event:
                logger.error(f"❌ المستند أو الحدث غير موجود")
                return False
            
            # التحقق من عدم وجود ربط موجود
            existing_link = session.query(EventDocument).filter(
                EventDocument.document_id == document_id,
                EventDocument.event_id == event_id
            ).first()
            
            if existing_link:
                logger.info(f"⏭️  الرابط موجود بالفعل: {document_id} → {event_id}")
                return True
            
            # حساب النقاط إذا لزم الأمر
            if auto_calculate or relevance_score is None:
                from core.storage.models import Document as DocModel, Event as EventModel
                
                doc_model = DocModel(
                    id=document.id,
                    title=document.title,
                    content=document.content,
                    source=document.source,
                    source_url=document.source_url,
                    published_at=document.published_at,
                    collected_at=document.collected_at,
                    language=document.language,
                    metadata=document.meta_data or {}
                )
                
                event_model = EventModel(
                    id=event.id,
                    title=event.title,
                    description=event.description or "",
                    category=event.category_id or "",
                    entities=event.entities or [],
                    documents=[],
                    first_seen=event.first_seen,
                    last_updated=event.last_updated,
                    trend_score=event.trend_score
                )
                
                source_trust = document.meta_data.get('source_trust_score', 0.5) if isinstance(document.meta_data, dict) else 0.5
                evidence_score = self.calculate_evidence_score(
                    doc_model,
                    event_model,
                    source_trust_score=source_trust
                )
                
                relevance_score = evidence_score.overall_score
            
            # إنشاء الرابط
            event_document = EventDocument(
                event_id=event_id,
                document_id=document_id,
                relevance_score=relevance_score,
                created_at=datetime.now()
            )
            
            session.add(event_document)
            session.commit()
            
            logger.info(
                f"✅ تم ربط المستند {document_id} بالحدث {event_id} "
                f"(Relevance: {relevance_score:.2f})"
            )
            
            return True
            
        except Exception as e:
            session.rollback()
            logger.error(f"❌ خطأ في link_document_to_event: {e}")
            return False
        finally:
            session.close()
    
    def get_event_evidence(
        self,
        event_id: str,
        min_relevance: float = 0.3,
        limit: Optional[int] = None
    ) -> List[Dict]:
        """
        الحصول على أدلة حدث
        
        Args:
            event_id: معرف الحدث
            min_relevance: الحد الأدنى لدرجة الصلة
            limit: حد عدد الأدلة
            
        Returns:
            قائمة الأدلة
        """
        session = self.Session()
        try:
            query = session.query(EventDocument).filter(
                EventDocument.event_id == event_id,
                EventDocument.relevance_score >= min_relevance
            ).order_by(EventDocument.relevance_score.desc())
            
            if limit:
                query = query.limit(limit)
            
            evidence_links = query.all()
            
            evidence_list = []
            for link in evidence_links:
                document = session.query(Document).filter(
                    Document.id == link.document_id
                ).first()
                
                if document:
                    evidence_list.append({
                        'document_id': document.id,
                        'title': document.title,
                        'source': document.source,
                        'source_url': document.source_url,
                        'published_at': document.published_at.isoformat() if document.published_at else None,
                        'relevance_score': link.relevance_score,
                        'created_at': link.created_at.isoformat() if link.created_at else None
                    })
            
            return evidence_list
            
        except Exception as e:
            logger.error(f"❌ خطأ في get_event_evidence: {e}")
            return []
        finally:
            session.close()
    
    def _calculate_text_similarity(self, text1: str, text2: str) -> float:
        """حساب التشابه النصي البسيط"""
        if not text1 or not text2:
            return 0.0
        
        words1 = set(text1.lower().split())
        words2 = set(text2.lower().split())
        
        if not words1 or not words2:
            return 0.0
        
        intersection = words1.intersection(words2)
        union = words1.union(words2)
        
        return len(intersection) / len(union) if union else 0.0
    
    def _calculate_keywords_match(
        self,
        document: DocumentModel,
        event: EventModel
    ) -> float:
        """حساب تطابق الكلمات المفتاحية"""
        # استخراج الكلمات المفتاحية من العنوان
        doc_keywords = set(document.title.lower().split()[:10])
        event_keywords = set(event.title.lower().split()[:10])
        
        if not doc_keywords or not event_keywords:
            return 0.0
        
        intersection = doc_keywords.intersection(event_keywords)
        union = doc_keywords.union(event_keywords)
        
        return len(intersection) / len(union) if union else 0.0


# Singleton
_evidence_linker_instance = None


def get_evidence_linker() -> EvidenceLinker:
    """الحصول على Evidence Linker (Singleton)"""
    global _evidence_linker_instance
    if _evidence_linker_instance is None:
        _evidence_linker_instance = EvidenceLinker()
    return _evidence_linker_instance
