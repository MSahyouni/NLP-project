"""
Cross-Source Deduplication
كشف التكرار عبر المصادر المختلفة
"""

import hashlib
import logging
from typing import List, Optional, Tuple
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from core.storage.database import Document, get_database_engine, get_session_factory
from core.storage.models import Document as DocumentModel
from core.ingestion.content_normalizer import ContentNormalizer
from core.ingestion.similarity import SimilarityCalculator
from configs.settings import settings

logger = logging.getLogger(__name__)


class DeduplicationEngine:
    """محرك كشف التكرار"""
    
    def __init__(self, settings_instance=None):
        """
        تهيئة محرك كشف التكرار
        
        Args:
            settings_instance: إعدادات النظام (اختياري) - إذا تم توفيرها، سيتم استخدامها لتكوين المحرك
        """
        settings_to_use = settings_instance or settings
        self.engine = get_database_engine(settings_to_use.DATABASE_URL)
        self.Session = get_session_factory(self.engine)
        self.normalizer = ContentNormalizer()
        self.similarity_calculator = SimilarityCalculator()
        
        # إعدادات قابلة للتكوين من settings
        self.similarity_threshold = getattr(settings_to_use, 'DEDUP_SIMILARITY_THRESHOLD', 0.85)
        self.time_window_hours = getattr(settings_to_use, 'DEDUP_TIME_WINDOW_HOURS', 24)
        self.max_candidates = getattr(settings_to_use, 'DEDUP_MAX_CANDIDATES', 50)
        self.max_similarity_compute = getattr(settings_to_use, 'DEDUP_MAX_SIMILARITY_COMPUTE', 100)
        self.use_weighted_similarity = getattr(settings_to_use, 'DEDUP_USE_WEIGHTED_SIMILARITY', True)
    
    def calculate_content_hash(self, title: str, content: str) -> str:
        """
        حساب Hash للمحتوى (مع تطبيع كامل)
        
        Args:
            title: العنوان
            content: المحتوى
            
        Returns:
            Hash string
        """
        # تطبيع العنوان والمحتوى
        normalized_text = self.normalizer.normalize_for_hash(title, content)
        
        # حساب Hash
        return hashlib.sha256(normalized_text.encode('utf-8')).hexdigest()
    
    def calculate_similarity(
        self,
        text1: str,
        text2: str,
        method: str = 'jaccard'
    ) -> float:
        """
        حساب التشابه بين نصين (0.0 - 1.0) مع تطبيع
        
        Args:
            text1: النص الأول
            text2: النص الثاني
            method: طريقة الحساب ('jaccard', 'cosine', 'tfidf')
            
        Returns:
            درجة التشابه
        """
        return self.similarity_calculator.calculate_similarity(text1, text2, method)
    
    def find_duplicate(
        self,
        document: DocumentModel,
        similarity_threshold: float = None,
        time_window_hours: int = None,
        max_candidates: int = None,
        max_similarity_compute: int = None,
        use_weighted_similarity: bool = None
    ) -> Optional[Document]:
        """
        البحث عن مستند مكرر (محسّن للأداء)
        
        Args:
            document: المستند الجديد
            similarity_threshold: عتبة التشابه (0.0 - 1.0) - إذا None، سيتم استخدام الإعدادات الافتراضية
            time_window_hours: نافذة زمنية للبحث (ساعات) - إذا None، سيتم استخدام الإعدادات الافتراضية
            max_candidates: حد أقصى للمرشحين من Candidate Retrieval - إذا None، سيتم استخدام الإعدادات الافتراضية
            max_similarity_compute: حد أقصى لحسابات Similarity الثقيلة - إذا None، سيتم استخدام الإعدادات الافتراضية
            use_weighted_similarity: استخدام weighted similarity - إذا None، سيتم استخدام الإعدادات الافتراضية
            
        Returns:
            المستند المكرر إن وجد، None خلاف ذلك
        """
        # استخدام الإعدادات من self إذا لم يتم توفيرها
        similarity_threshold = similarity_threshold if similarity_threshold is not None else self.similarity_threshold
        time_window_hours = time_window_hours if time_window_hours is not None else self.time_window_hours
        max_candidates = max_candidates if max_candidates is not None else self.max_candidates
        max_similarity_compute = max_similarity_compute if max_similarity_compute is not None else self.max_similarity_compute
        use_weighted_similarity = use_weighted_similarity if use_weighted_similarity is not None else self.use_weighted_similarity
        
        session = self.Session()
        try:
            # المرحلة 1: Hash-based (سريع)
            content_hash = self.calculate_content_hash(document.title, document.content)
            
            exact_duplicate = session.query(Document).filter(
                Document.content_hash == content_hash,
                Document.id != document.id
            ).first()
            
            if exact_duplicate:
                logger.debug(f"✅ تكرار مطابق (Hash): {exact_duplicate.id}")
                return exact_duplicate
            
            # المرحلة 2: Candidate Retrieval (Blocking - سريع)
            candidates = self._retrieve_candidates(
                session,
                document,
                time_window_hours,
                max_candidates
            )
            
            if not candidates:
                return None
            
            # المرحلة 3: Similarity Calculation (ثقيل - فقط على المرشحين)
            similarity_count = 0
            for doc in candidates:
                if similarity_count >= max_similarity_compute:
                    logger.debug(f"⏹️  تم الوصول للحد الأقصى لحسابات Similarity: {max_similarity_compute}")
                    break
                
                # Quick title similarity (سريع)
                title_sim = self._quick_title_similarity(document.title, doc.title)
                if title_sim < 0.3:  # تخطي إذا كان العنوان مختلف جداً
                    continue
                
                similarity_count += 1
                
                # Full similarity (ثقيل) - استخدام weighted similarity إذا متوفر
                if use_weighted_similarity:
                    avg_similarity = self.similarity_calculator.calculate_weighted_similarity(
                        document.title,
                        document.content[:1000] if document.content else "",
                        doc.title,
                        doc.content[:1000] if doc.content else "",
                        title_weight=0.6,
                        content_weight=0.4,
                        method='jaccard'
                    )
                else:
                    content1 = document.content[:500] if document.content and len(document.content) > 500 else (document.content or "")
                    content2 = doc.content[:500] if doc.content and len(doc.content) > 500 else (doc.content or "")
                    content_similarity = self.calculate_similarity(content1, content2)
                    avg_similarity = (title_sim * 0.6) + (content_similarity * 0.4)

                # Optional: blend with embedding similarity when AI_DEDUP_USE_EMBEDDINGS
                if getattr(settings, "AI_DEDUP_USE_EMBEDDINGS", False):
                    try:
                        from core.ai.embeddings import get_embedding_service
                        svc = get_embedding_service()
                        if svc.is_available():
                            t1 = f"{document.title or ''} {(document.content or '')[:1500]}"
                            t2 = f"{doc.title or ''} {(doc.content or '')[:1500]}"
                            e1, e2 = svc.embed(t1), svc.embed(t2)
                            if e1 and e2:
                                emb_sim = svc.cosine_similarity(e1, e2)
                                avg_similarity = 0.6 * avg_similarity + 0.4 * max(0.0, min(1.0, emb_sim))
                    except Exception as e:
                        logger.debug("Dedup embedding skip: %s", e)
                
                if avg_similarity >= similarity_threshold:
                    logger.info(
                        f"✅ تكرار مشابه (Similarity: {avg_similarity:.2f}): {doc.id}"
                    )
                    return doc
            
            return None
            
        except Exception as e:
            logger.error(f"❌ خطأ في find_duplicate: {e}")
            return None
        finally:
            session.close()
    
    def _retrieve_candidates(
        self,
        session: Session,
        document: DocumentModel,
        time_window_hours: int,
        max_candidates: int
    ) -> List[Document]:
        """
        Candidate Retrieval (Blocking) - سريع
        
        Filters:
        - نفس اللغة
        - نفس اليوم (أو قريب)
        - تشابه عنوان بسيط
        - طول النص متقارب
        """
        time_threshold = datetime.now() - timedelta(hours=time_window_hours)
        
        # Blocking 1: نفس اللغة + نفس اليوم
        doc_date = document.published_at.date() if document.published_at else datetime.now().date()
        
        query = session.query(Document).filter(
            Document.published_at >= time_threshold,
            Document.id != document.id,
            Document.is_duplicate == False,
            Document.language == document.language
        )
        
        # Blocking 2: نفس اليوم (أو ±1 يوم) + تحسينات
        candidates = []
        doc_title_words = set(document.title.lower().split()[:5])  # أول 5 كلمات
        doc_length = len(document.content)
        
        # استخراج كلمات مهمة من العنوان (إزالة stop words بسيطة)
        stop_words_simple = {'في', 'من', 'على', 'إلى', 'عن', 'أن', 'إن', 'هذا', 'هذه', 'ذلك', 'التي', 'الذي', 'و', 'أو', 'لكن', 'ال', 'أ', 'ب', 'ت', 'ث', 'ج', 'ح', 'خ', 'د', 'ذ', 'ر', 'ز', 'س', 'ش', 'ص', 'ض', 'ط', 'ظ', 'ع', 'غ', 'ف', 'ق', 'ك', 'ل', 'م', 'ن', 'ه', 'و', 'ي', 'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by'}
        doc_title_keywords = {w for w in doc_title_words if w not in stop_words_simple and len(w) > 2}
        
        for day_offset in [0, -1, 1]:  # نفس اليوم، يوم قبل، يوم بعد
            target_date = doc_date + timedelta(days=day_offset)
            day_docs = query.filter(
                Document.published_at >= datetime.combine(target_date, datetime.min.time()),
                Document.published_at < datetime.combine(target_date + timedelta(days=1), datetime.min.time())
            ).limit(max_candidates * 2).all()  # جلب أكثر قليلاً للفلترة
            
            # Blocking 3: Quick title/length filter (محسّن)
            for doc in day_docs:
                # Quick title overlap (محسّن - استخدام keywords)
                doc_title_words_set = set(doc.title.lower().split()[:5])
                doc_title_keywords_set = {w for w in doc_title_words_set if w not in stop_words_simple and len(w) > 2}
                
                # حساب التداخل (keywords أولاً، ثم جميع الكلمات)
                if doc_title_keywords:
                    keyword_overlap = len(doc_title_keywords.intersection(doc_title_keywords_set))
                    if keyword_overlap == 0:
                        # محاولة ثانية: تداخل بسيط
                        title_overlap = len(doc_title_words.intersection(doc_title_words_set))
                        if title_overlap == 0:
                            continue
                else:
                    # fallback: استخدام جميع الكلمات
                    title_overlap = len(doc_title_words.intersection(doc_title_words_set))
                    if title_overlap == 0:
                        continue
                
                # Length similarity (نفس الطول تقريباً) - محسّن
                doc_length_diff = abs(len(doc.content) - doc_length) / max(doc_length, 1)
                if doc_length_diff > 0.6:  # فرق أكثر من 60% (كان 50%)
                    continue
                
                # فحص إضافي: نفس المصدر (إذا كان متوفراً)
                if hasattr(document, 'source') and hasattr(doc, 'source'):
                    if document.source == doc.source:
                        # نفس المصدر = احتمال تكرار أعلى
                        candidates.insert(0, doc)  # إضافة في البداية (أولوية)
                    else:
                        candidates.append(doc)
                else:
                    candidates.append(doc)
                
                if len(candidates) >= max_candidates:
                    break
            
            if len(candidates) >= max_candidates:
                break
        
        total_checked = sum(len(query.filter(
            Document.published_at >= datetime.combine(doc_date + timedelta(days=offset), datetime.min.time()),
            Document.published_at < datetime.combine(doc_date + timedelta(days=offset+1), datetime.min.time())
        ).all()) for offset in [0, -1, 1])
        
        logger.debug(f"📋 Candidate Retrieval: {len(candidates)} مرشح من ~{total_checked} مستند")
        return candidates[:max_candidates]
    
    def _quick_title_similarity(self, title1: str, title2: str) -> float:
        """حساب تشابه سريع للعناوين (بدون تطبيع كامل)"""
        words1 = set(title1.lower().split()[:10])
        words2 = set(title2.lower().split()[:10])
        
        if not words1 or not words2:
            return 0.0
        
        intersection = words1.intersection(words2)
        union = words1.union(words2)
        
        return len(intersection) / len(union) if union else 0.0
    
    def mark_as_duplicate(
        self,
        document_id: str,
        original_document_id: str
    ) -> bool:
        """
        تحديد مستند كمكرر
        
        Args:
            document_id: معرف المستند المكرر
            original_document_id: معرف المستند الأصلي
            
        Returns:
            True إذا نجح، False خلاف ذلك
        """
        session = self.Session()
        try:
            document = session.query(Document).filter(Document.id == document_id).first()
            if not document:
                return False
            
            document.is_duplicate = True
            document.duplicate_of = original_document_id
            session.commit()
            
            logger.info(f"✅ تم تحديد المستند {document_id} كمكرر للمستند {original_document_id}")
            return True
            
        except Exception as e:
            session.rollback()
            logger.error(f"❌ خطأ في mark_as_duplicate: {e}")
            return False
        finally:
            session.close()
    
    def check_and_mark_duplicates(
        self,
        documents: List[DocumentModel],
        similarity_threshold: float = 0.85
    ) -> Tuple[List[DocumentModel], int]:
        """
        فحص قائمة مستندات وتحديد المكررات
        
        Args:
            documents: قائمة المستندات الجديدة
            similarity_threshold: عتبة التشابه
            
        Returns:
            (قائمة المستندات غير المكررة, عدد المكررات)
        """
        unique_documents = []
        duplicate_count = 0
        
        for doc in documents:
            duplicate = self.find_duplicate(
                doc, 
                similarity_threshold=similarity_threshold,
                use_weighted_similarity=self.use_weighted_similarity
            )
            
            if duplicate:
                # حفظ Hash للمستند الجديد
                content_hash = self.calculate_content_hash(doc.title, doc.content)
                if not doc.metadata:
                    doc.metadata = {}
                doc.metadata['content_hash'] = content_hash
                doc.metadata['duplicate_of'] = duplicate.id
                duplicate_count += 1
                logger.debug(f"⏭️  تخطي مستند مكرر: {doc.title[:50]}...")
            else:
                # حساب Hash للمستند الجديد
                content_hash = self.calculate_content_hash(doc.title, doc.content)
                if not doc.metadata:
                    doc.metadata = {}
                doc.metadata['content_hash'] = content_hash
                unique_documents.append(doc)
        
        logger.info(f"✅ تم فحص {len(documents)} مستند: {len(unique_documents)} فريد، {duplicate_count} مكرر")
        return unique_documents, duplicate_count
