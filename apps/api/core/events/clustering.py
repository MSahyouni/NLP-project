"""
Event Clustering
تجميع الأحداث المتشابهة
"""

import logging
from typing import List, Dict
from datetime import datetime, timedelta
from collections import defaultdict
from core.storage.models import Document, Event

logger = logging.getLogger(__name__)


class EventClustering:
    """تجميع الأحداث"""
    
    def __init__(self, similarity_threshold: float = 0.7, duplicate_threshold: float = 0.85):
        """
        تهيئة التجميع
        
        Args:
            similarity_threshold: عتبة التشابه (0-1)
        """
        self.similarity_threshold = similarity_threshold
        self.entity_linker = EntityLinker()  # إضافة رابط الكيانات
        self.duplicate_detector = DuplicateDetector(duplicate_threshold)  # إضافة كاشف التكرار
        self.event_scorer = EventScorer()
        try:
            from configs.settings import settings
            self._use_embeddings = bool(getattr(settings, "AI_CLUSTERING_USE_EMBEDDINGS", False))
        except Exception:
            self._use_embeddings = False
        self._embed_svc = None  # lazy init
        self.event_engine = None  # lazy init - defer heavy initialization
        self._event_engine_initialized = False

    def _get_event_engine(self):
        """Lazily initialize Event Engine on first use (defers heavy work from startup)"""
        if not self._event_engine_initialized:
            try:
                from core.events.event_engine import get_event_engine
                self.event_engine = get_event_engine()
                logger.info("✅ تم دمج Event Engine مع Event Clustering")
            except ImportError:
                self.event_engine = None
                logger.warning("⚠️ Event Engine غير متاح")
            self._event_engine_initialized = True
        return self.event_engine 

    def _get_embedding_service(self):
        if self._embed_svc is None:
            try:
                from core.ai.embeddings import get_embedding_service
                self._embed_svc = get_embedding_service()
            except Exception:
                self._embed_svc = False
        return self._embed_svc if self._embed_svc else None

    def calculate_similarity(self, doc1: Document, doc2: Document) -> float:
        """
        حساب التشابه بين مستندين.
        عند تفعيل AI_CLUSTERING_USE_EMBEDDINGS يستخدم تشابه دلالي (cosine على embeddings).
        """
        if getattr(self, "_use_embeddings", False):
            svc = self._get_embedding_service()
            if svc and svc.is_available():
                t1 = f"{getattr(doc1, 'title', '') or ''} {getattr(doc1, 'content', '') or ''}".strip()[:2000]
                t2 = f"{getattr(doc2, 'title', '') or ''} {getattr(doc2, 'content', '') or ''}".strip()[:2000]
                if t1 and t2:
                    e1, e2 = svc.embed(t1), svc.embed(t2)
                    if e1 and e2:
                        sim = svc.cosine_similarity(e1, e2)
                        return max(0.0, min(1.0, sim))
        # طريقة بسيطة: مقارنة الكلمات المشتركة
        words1 = set((getattr(doc1, "title", "") or "").lower().split() + ((getattr(doc1, "content", "") or "").lower().split()[:50]))
        words2 = set((getattr(doc2, "title", "") or "").lower().split() + ((getattr(doc2, "content", "") or "").lower().split()[:50]))
        if not words1 or not words2:
            return 0.0
        intersection = words1.intersection(words2)
        union = words1.union(words2)
        return len(intersection) / len(union) if union else 0.0
    
    def cluster_documents(self, documents: List[Document], existing_events: List[Event] = None) -> List[Event]:
        """
        تجميع المستندات في أحداث محسّن
        """
        if not documents:
            return []

        # ترتيب المستندات حسب التاريخ (الأحدث أولاً)
        documents = sorted(documents, key=lambda x: x.published_at, reverse=True)
    
        # تجميع محسّن: استخدام تشابه متعدد المستويات
        clusters = self._cluster_by_similarity(documents)
    
        events = []
        for cluster in clusters:
            if len(cluster) >= 1:  # السماح بالأحداث الفردية
                event = self._create_event_from_cluster(cluster)
                # تعزيز الحدث بالكيانات والذكاء
                event = self.entity_linker.enhance_event_with_intelligence(event, cluster)
                events.append(event)
    
        # منع التكرار داخل الأحداث الجديدة
        events = self.duplicate_detector.merge_similar_events(events)
    
        # منع التكرار مع الأحداث الموجودة
        if existing_events:
            events = self.duplicate_detector.find_duplicates(events, existing_events)
    
        return events


    def _cluster_by_similarity(self, documents: List[Document]) -> List[List[Document]]:
        """
        تجميع محسّن باستخدام تشابه متعدد المستويات
        يحسّن التجميع حسب (نوع الحدث + موقع + bucket زمني)
        """
        if not documents:
            return []
        
        # المرحلة 1: تجميع أولي حسب Bucket زمني (6 ساعات)
        time_buckets = self._group_by_time_bucket(documents, hours=6)
        
        clusters = []
        used = set()
        
        # المرحلة 2: تجميع داخل كل bucket حسب (نوع الحدث + موقع + تشابه نصي)
        for bucket_docs in time_buckets:
            if not bucket_docs:
                continue
            
            # تجميع حسب نوع الحدث (من metadata أو category)
            event_type_groups = self._group_by_event_type(bucket_docs)
            
            for event_type, type_docs in event_type_groups.items():
                # تجميع حسب الموقع الجغرافي
                location_groups = self._group_by_location(type_docs)
                
                for location, location_docs in location_groups.items():
                    # تجميع نصي داخل نفس النوع والموقع
                    type_location_clusters = self._cluster_by_text_similarity(
                        location_docs, 
                        used_indices=used,
                        start_index=len(documents) - len(bucket_docs)
                    )
                    clusters.extend(type_location_clusters)
        
        # المرحلة 3: دمج العناقيد المتشابهة جداً (Entity-based + Keyword-based)
        merged_clusters = self._merge_similar_clusters(clusters)
        
        return merged_clusters
    
    def _group_by_time_bucket(self, documents: List[Document], hours: int = 6) -> List[List[Document]]:
        """تجميع المستندات حسب Bucket زمني"""
        from collections import defaultdict
        
        buckets = defaultdict(list)
        
        for doc in documents:
            # تقريب إلى أقرب bucket (6 ساعات)
            bucket_time = doc.published_at.replace(
                minute=0, 
                second=0, 
                microsecond=0
            )
            # تقريب إلى أقرب 6 ساعات
            bucket_hour = (bucket_time.hour // hours) * hours
            bucket_key = bucket_time.replace(hour=bucket_hour)
            
            buckets[bucket_key].append(doc)
        
        # ترتيب حسب الوقت (الأحدث أولاً)
        sorted_buckets = sorted(buckets.items(), key=lambda x: x[0], reverse=True)
        return [docs for _, docs in sorted_buckets]
    
    def _group_by_event_type(self, documents: List[Document]) -> Dict[str, List[Document]]:
        """تجميع المستندات حسب نوع الحدث"""
        from collections import defaultdict
        
        type_groups = defaultdict(list)
        
        for doc in documents:
            # استخراج نوع الحدث من metadata (يدعم metadata و meta_data)
            event_type = "GENERAL"
            doc_metadata = None
            
            if hasattr(doc, 'metadata') and doc.metadata:
                doc_metadata = doc.metadata
            elif hasattr(doc, 'meta_data') and doc.meta_data:
                doc_metadata = doc.meta_data
            
            if doc_metadata and isinstance(doc_metadata, dict):
                event_type = doc_metadata.get('event_type', 'GENERAL')
                category = doc_metadata.get('category', '')
                if category:
                    event_type = category.upper()
            
            type_groups[event_type].append(doc)
        
        return dict(type_groups)
    
    def _group_by_location(self, documents: List[Document]) -> Dict[str, List[Document]]:
        """تجميع المستندات حسب الموقع الجغرافي"""
        from collections import defaultdict
        
        location_groups = defaultdict(list)
        
        for doc in documents:
            # استخراج الموقع من metadata أو entities (يدعم metadata و meta_data)
            location = "UNKNOWN"
            doc_metadata = None
            
            if hasattr(doc, 'metadata') and doc.metadata:
                doc_metadata = doc.metadata
            elif hasattr(doc, 'meta_data') and doc.meta_data:
                doc_metadata = doc.meta_data
            
            if doc_metadata and isinstance(doc_metadata, dict):
                # محاولة استخراج الموقع من entities
                entities = doc_metadata.get('entities', [])
                for entity in entities:
                    if isinstance(entity, dict):
                        if entity.get('label') == 'LOCATION':
                            location = entity.get('text', 'UNKNOWN')
                            break
                
                # محاولة من metadata مباشرة
                if location == "UNKNOWN":
                    location = doc_metadata.get('location', 'UNKNOWN')
            
            location_groups[location].append(doc)
        
        return dict(location_groups)
    
    def _cluster_by_text_similarity(
        self, 
        documents: List[Document], 
        used_indices: set,
        start_index: int = 0
    ) -> List[List[Document]]:
        """تجميع نصي داخل مجموعة من المستندات"""
        clusters = []
        local_used = set()
        
        for i, doc1 in enumerate(documents):
            if i in local_used:
                continue
            
            cluster = [doc1]
            local_used.add(i)
            
            for j, doc2 in enumerate(documents[i+1:], start=i+1):
                if j in local_used:
                    continue
                
                # حساب تشابه متعدد المستويات
                title_sim = self.calculate_similarity(doc1, doc2)
                text_sim = self.calculate_text_similarity(doc1.content, doc2.content)
                temporal_sim = self.calculate_temporal_similarity(doc1, doc2)
                
                # Entity-based similarity
                entity_sim = self._calculate_entity_similarity(doc1, doc2)
                
                # Keyword-based similarity
                keyword_sim = self._calculate_keyword_similarity(doc1, doc2)
                
                # متوسط مرجح للتشابه (مع إضافة Entity و Keyword)
                overall_sim = (
                    title_sim * 0.3 + 
                    text_sim * 0.25 + 
                    temporal_sim * 0.15 +
                    entity_sim * 0.15 +
                    keyword_sim * 0.15
                )
                
                if overall_sim >= self.similarity_threshold:
                    cluster.append(doc2)
                    local_used.add(j)
            
            if cluster:
                clusters.append(cluster)
        
        return clusters
    
    def _calculate_entity_similarity(self, doc1: Document, doc2: Document) -> float:
        """حساب التشابه بناءً على الكيانات"""
        entities1 = set()
        entities2 = set()
        
        # استخراج الكيانات من doc1 (يدعم metadata و meta_data)
        doc1_metadata = None
        if hasattr(doc1, 'metadata') and doc1.metadata:
            doc1_metadata = doc1.metadata
        elif hasattr(doc1, 'meta_data') and doc1.meta_data:
            doc1_metadata = doc1.meta_data
        
        if doc1_metadata and isinstance(doc1_metadata, dict):
            doc_entities = doc1_metadata.get('entities', [])
            for entity in doc_entities:
                if isinstance(entity, dict):
                    entities1.add(entity.get('text', '').lower())
                elif isinstance(entity, str):
                    entities1.add(entity.lower())
        
        # استخراج الكيانات من doc2
        doc2_metadata = None
        if hasattr(doc2, 'metadata') and doc2.metadata:
            doc2_metadata = doc2.metadata
        elif hasattr(doc2, 'meta_data') and doc2.meta_data:
            doc2_metadata = doc2.meta_data
        
        if doc2_metadata and isinstance(doc2_metadata, dict):
            doc_entities = doc2_metadata.get('entities', [])
            for entity in doc_entities:
                if isinstance(entity, dict):
                    entities2.add(entity.get('text', '').lower())
                elif isinstance(entity, str):
                    entities2.add(entity.lower())
        
        if not entities1 and not entities2:
            return 0.5  # لا توجد كيانات = درجة متوسطة
        
        if not entities1 or not entities2:
            return 0.0
        
        # Jaccard Similarity
        intersection = entities1.intersection(entities2)
        union = entities1.union(entities2)
        
        return len(intersection) / len(union) if union else 0.0
    
    def _calculate_keyword_similarity(self, doc1: Document, doc2: Document) -> float:
        """حساب التشابه بناءً على الكلمات المفتاحية"""
        import re
        from collections import Counter
        
        def extract_keywords(text, top_n=10):
            """استخراج أهم الكلمات المفتاحية"""
            # تنظيف النص
            text = re.sub(r'[^\u0600-\u06FF\s]', ' ', text)
            words = text.lower().split()
            
            # إزالة كلمات التوقف
            stop_words = {
                'في', 'من', 'على', 'إلى', 'عن', 'أن', 'إن', 'هذا', 'هذه',
                'ذلك', 'التي', 'الذي', 'كان', 'كانت', 'و', 'أو', 'لكن', 'ال', 'أ', 'ب', 'ت', 'ث'
            }
            words = [w for w in words if len(w) > 2 and w not in stop_words]
            
            # حساب التكرار
            word_counts = Counter(words)
            return set([word for word, _ in word_counts.most_common(top_n)])
        
        keywords1 = extract_keywords(f"{doc1.title} {doc1.content[:500]}")
        keywords2 = extract_keywords(f"{doc2.title} {doc2.content[:500]}")
        
        if not keywords1 and not keywords2:
            return 0.0
        
        if not keywords1 or not keywords2:
            return 0.0
        
        intersection = keywords1.intersection(keywords2)
        union = keywords1.union(keywords2)
        
        return len(intersection) / len(union) if union else 0.0
    
    def _merge_similar_clusters(self, clusters: List[List[Document]]) -> List[List[Document]]:
        """دمج العناقيد المتشابهة جداً"""
        if not clusters:
            return []
        
        merged = []
        used = set()
        
        for i, cluster1 in enumerate(clusters):
            if i in used:
                continue
            
            current_cluster = cluster1[:]
            used.add(i)
            
            for j, cluster2 in enumerate(clusters[i+1:], start=i+1):
                if j in used:
                    continue
                
                # حساب التشابه بين العناقيد
                cluster_sim = self._calculate_cluster_similarity(cluster1, cluster2)
                
                if cluster_sim >= 0.8:  # عتبة عالية للدمج
                    current_cluster.extend(cluster2)
                    used.add(j)
            
            merged.append(current_cluster)
        
        return merged
    
    def _calculate_cluster_similarity(
        self, 
        cluster1: List[Document], 
        cluster2: List[Document]
    ) -> float:
        """حساب التشابه بين عنقودين"""
        if not cluster1 or not cluster2:
            return 0.0
        
        # حساب متوسط التشابه بين جميع أزواج المستندات
        similarities = []
        for doc1 in cluster1[:3]:  # أول 3 مستندات فقط للسرعة
            for doc2 in cluster2[:3]:
                title_sim = self.calculate_similarity(doc1, doc2)
                text_sim = self.calculate_text_similarity(doc1.content, doc2.content)
                entity_sim = self._calculate_entity_similarity(doc1, doc2)
                
                overall = (title_sim * 0.4) + (text_sim * 0.4) + (entity_sim * 0.2)
                similarities.append(overall)
        
        return sum(similarities) / len(similarities) if similarities else 0.0






    
    def _create_event_from_cluster(self, cluster: List[Document]) -> Event:
        """
        إنشاء حدث من مجموعة مستندات
        
        Args:
            cluster: مجموعة المستندات
            
        Returns:
            حدث
        """
        # اختيار أفضل عنوان (الأطول أو الأكثر شمولاً)
        titles = [doc.title for doc in cluster if doc.title]
        title = max(titles, key=len) if titles else "حدث غير محدد"

        # دمج المحتوى بطريقة ذكية
        contents = []
        for doc in cluster[:5]:  # أول 5 مستندات فقط
            content = doc.content[:300]  # أول 300 حرف
            if content not in [c[:300] for c in contents]:  # تجنب التكرار
                contents.append(content)
        
        # استخدام أول مستند كعنوان
        # title = cluster[0].title
        
        # دمج المحتوى
        # descriptions = [doc.content[:200] for doc in cluster[:3]]
        # description = " | ".join(descriptions)
        description = " | ".join(contents[:3])  # أول 3 محتويات
        
        # التواريخ
        dates = [doc.published_at for doc in cluster]
        first_seen = min(dates)
        last_updated = max(dates)
        
        # حساب trend_score (عدد المستندات)
        # حساب trend_score محسّن
        # العوامل: عدد المستندات، الانتشار الزمني، تنوع المصادر
        # trend_score = len(cluster)
        doc_count = len(cluster)
        time_span = (last_updated - first_seen).total_seconds() / 3600  # بالساعات
        sources = len(set(doc.source for doc in cluster))

        # صيغة حساب النتيجة
        base_score = doc_count * 10
        time_bonus = max(0, 24 - time_span)  # مكافأة للأحداث السريعة
        source_bonus = sources * 5  # مكافأة لتنوع المصادر

        trend_score = base_score + time_bonus + source_bonus

        # تحديد الفئة الرئيسية
        categories = []
        for doc in cluster:
            # افتراض وجود تصنيفات في metadata
            if hasattr(doc, 'meta_data') and doc.meta_data:
                categories.extend(doc.meta_data.get('categories', []))

        category = max(set(categories), key=categories.count) if categories else ""

        # استخراج الكيانات من المستندات
        all_text = " ".join([doc.content for doc in cluster[:3]])  # أول 3 مستندات
        entities = self.entity_linker.extract_entities_from_text(all_text)
    
        # إنشاء قائمة IDs المستندات
        document_ids = [doc.id for doc in cluster if doc.id]
        
        event = Event(
            title=title,
            description=description,
            category=category,  # سيتم تحديده لاحقاً
            entities=entities,  # سيتم ملؤه لاحقاً
            # documents=[doc.id for doc in cluster if doc.id],
            documents=document_ids,
            first_seen=first_seen,
            last_updated=last_updated,
            trend_score=trend_score,
            metadata={
                "cluster_size": len(cluster),
                "sources_count": sources,
                "time_span_hours": time_span,
                "avg_similarity": self.similarity_threshold
            }

        )

        # حساب نقاط الأهمية
        event_score = self.event_scorer.calculate_event_score(event, cluster)
        event.metadata["event_score"] = event_score
        
        # =====================================================
        # دمج Event Engine
        # =====================================================
        if self._get_event_engine():
            try:
                # حساب Event Confidence Score محسّن
                source_trust_scores = []
                unique_source_names = set()
                
                for doc in cluster:
                    # محاولة الحصول على trust_score من metadata أو source
                    if hasattr(doc, 'metadata') and doc.metadata:
                        trust_score = doc.metadata.get('source_trust_score', 0.5)
                        source_trust_scores.append(trust_score)
                    elif hasattr(doc, 'meta_data') and doc.meta_data:
                        if isinstance(doc.meta_data, dict):
                            trust_score = doc.meta_data.get('source_trust_score', 0.5)
                            source_trust_scores.append(trust_score)
                        else:
                            source_trust_scores.append(0.5)
                    else:
                        source_trust_scores.append(0.5)  # افتراضي
                    
                    # جمع المصادر الفريدة
                    if hasattr(doc, 'source') and doc.source:
                        unique_source_names.add(doc.source)
                
                # حساب الحداثة (ساعات منذ آخر تحديث)
                now = datetime.now()
                recency_hours = (now - last_updated).total_seconds() / 3600
                
                # حساب Entity Consistency
                # استخراج الكيانات أولاً (قبل استخدامها)
                entities_dict = []
                for doc in cluster:
                    if hasattr(doc, 'metadata') and doc.metadata:
                        doc_entities = doc.metadata.get('entities', [])
                        if isinstance(doc_entities, list):
                            entities_dict.extend([
                                {'text': e.get('text', ''), 'label': e.get('label', 'UNKNOWN')}
                                if isinstance(e, dict) else {'text': str(e), 'label': 'UNKNOWN'}
                                for e in doc_entities
                            ])
                
                documents_dict = [
                    {
                        'id': doc.id,
                        'title': doc.title,
                        'published_at': doc.published_at,
                        'source': doc.source,
                        'metadata': doc.meta_data if hasattr(doc, 'meta_data') else {}
                    }
                    for doc in cluster
                ]
                entity_consistency = self._get_event_engine().calculate_entity_consistency(
                    documents_dict,
                    entities=entities_dict if entities_dict else None
                )
                
                confidence_score = self._get_event_engine().calculate_confidence_score(
                    source_count=sources,
                    source_trust_scores=source_trust_scores if source_trust_scores else None,
                    recency_hours=recency_hours,
                    entity_consistency=entity_consistency,
                    unique_sources=len(unique_source_names)
                )
                
                # بناء Timeline
                documents_dict = [
                    {
                        'id': doc.id,
                        'title': doc.title,
                        'published_at': doc.published_at,
                        'source': doc.source,
                    }
                    for doc in cluster
                ]
                timeline = self._get_event_engine().build_event_timeline(documents_dict, first_seen)
                
                # استخراج المواقع الجغرافية (entities_dict تم تعريفه أعلاه)
                locations = self._get_event_engine().extract_geographic_locations(
                    documents_dict,
                    entities=entities_dict
                )
                
                # تحديد حالة الحدث
                timeline_entries = [
                    type('obj', (object,), {
                        'source_count': entry.source_count,
                        'confidence_score': entry.confidence_score,
                        'timestamp': entry.timestamp,
                    })()
                    for entry in timeline
                ]
                
                status = self._get_event_engine().determine_event_status(
                    source_count=sources,
                    confidence_score=confidence_score,
                    first_seen=first_seen,
                    last_updated=last_updated,
                    timeline=timeline_entries,
                    source_trust_scores=source_trust_scores if source_trust_scores else None
                )
                
                # تحديث metadata بالبيانات من Event Engine
                event.metadata.update({
                    'confidence_score': confidence_score,
                    'status': status.value if hasattr(status, 'value') else str(status),
                    'geographic_locations': [
                        {
                            'name': loc.name,
                            'confidence': loc.confidence,
                            'region': loc.region,
                            'country': loc.country,
                        }
                        for loc in locations
                    ],
                    'timeline': [
                        {
                            'timestamp': entry.timestamp.isoformat(),
                            'action': entry.action,
                            'source_count': entry.source_count,
                            'confidence_score': entry.confidence_score,
                        }
                        for entry in timeline
                    ],
                })
                
                logger.debug(f"✅ تم تطبيق Event Engine على الحدث: {title[:50]}")
                
            except Exception as e:
                logger.error(f"❌ خطأ في دمج Event Engine: {e}")
        
        # --------------------------------------------------
        # 🔗 ربط الأدلة بالحدث (Evidence Linking)
        # --------------------------------------------------
        try:
            from core.events.evidence import get_evidence_linker
            evidence_linker = get_evidence_linker()
            
            # ربط جميع المستندات في العنقود بالحدث (بعد حفظ الحدث في DB)
            # ملاحظة: يجب حفظ الحدث أولاً في DB للحصول على event.id
            # سيتم الربط لاحقاً عند حفظ الحدث في DB
            
            logger.debug(f"🔗 Evidence Linker جاهز للربط عند حفظ الحدث")
        except ImportError:
            logger.debug("⚠️ Evidence Linker غير متاح (اختياري)")
        except Exception as e:
            logger.warning(f"⚠️  خطأ في تهيئة Evidence Linker: {e}")
        
        return event

    def calculate_text_similarity(self, text1: str, text2: str) -> float:
        """
        حساب التشابه النصي المحسّن
        """
        import re
    
        # تنظيف النصوص
        def clean_text(text):
            # إزالة علامات الترقيم والمسافات الزائدة
            text = re.sub(r'[^\w\s]', '', text)
            words = text.lower().split()
            return set(words)
    
        words1 = clean_text(text1)
        words2 = clean_text(text2)
    
        if not words1 or not words2:
            return 0.0
    
        intersection = words1.intersection(words2)
        union = words1.union(words2)
    
        return len(intersection) / len(union)

    def calculate_temporal_similarity(self, doc1: Document, doc2: Document) -> float:
        """
        حساب التشابه الزمني
        """
        from datetime import datetime
    
        time_diff = abs((doc1.published_at - doc2.published_at).total_seconds()) / 3600  # بالساعات
    
        # تشابه زمني: الأقرب زمنياً أكثر تشابهاً
        if time_diff <= 1:  # نفس الساعة
            return 1.0
        elif time_diff <= 6:  # نفس اليوم
            return 0.8
        elif time_diff <= 24:  # 24 ساعة
            return 0.6
        elif time_diff <= 72:  # 3 أيام
            return 0.4
        else:
            return 0.1

    def calculate_semantic_similarity(self, doc1: Document, doc2: Document) -> float:
        """
        حساب التشابه الدلالي المتقدم
        """
        # دمج العنوان والمحتوى
        text1 = f"{doc1.title} {doc1.content[:500]}"
        text2 = f"{doc2.title} {doc2.content[:500]}"
    
        # حساب التشابه النصي
        text_sim = self.calculate_text_similarity(text1, text2)
    
        # حساب التشابه الزمني
        temporal_sim = self.calculate_temporal_similarity(doc1.published_at, doc2.published_at)
    
        # التشابه الإجمالي = متوسط مرجح
        return (text_sim * 0.7) + (temporal_sim * 0.3)

class EntityLinker:
    """
    ربط ذكي بين الكيانات والأحداث
    """
    
    def __init__(self):
        self.entity_cache = {}  # لتخزين الكيانات المستخرجة
    
    def extract_entities_from_text(self, text: str) -> List[str]:
        """
        استخراج الكيانات من النص (أسماء، أماكن، تاريخ)
        """
        import re
        
        entities = []
        
        # أنماط استخراج بسيطة للكيانات العربية
        patterns = {
            'PERSON': r'\b(?:السيد|الدكتور|الأستاذ|الشيخ|الرئيس|الوزير)\s+[أ-ي\s]+(?:بن|ابن)?\s*[أ-ي]+',
            'ORGANIZATION': r'\b(?:وزارة|جامعة|شركة|منظمة|حركة|جماعة|حزب|مؤسسة)\s+[أ-ي\s]+',
            'LOCATION': r'\b(?:مدينة|محافظة|قرية|دولة|جمهورية|إمارة)\s+[أ-ي\s]+|\bسوريا|العراق|لبنان|الأردن|مصر|السعودية|الكويت|قطر|البحرين|الإمارات',
            'MILITARY': r'\b(?:الجيش|القوات المسلحة|الجيش السوري|الجيش العراقي|الجيش اللبناني)\b',
            'TERROR_GROUP': r'\b(?:داعش|النصرة|القاعدة|حزب الله|حماس|فتح)\b'
        }
        
        for entity_type, pattern in patterns.items():
            matches = re.findall(pattern, text, re.IGNORECASE)
            entities.extend([match.strip() for match in matches if len(match.strip()) > 3])
        
        # إزالة التكرارات مع الحفاظ على الترتيب
        unique_entities = []
        seen = set()
        for entity in entities:
            if entity not in seen:
                unique_entities.append(entity)
                seen.add(entity)
        
        return unique_entities[:15]  # حد أقصى 15 كيان
    
    def link_entities_to_event(self, event: Event, documents: List[Document]) -> Event:
        """
        ربط الكيانات بالحدث
        """
        all_entities = set()
        
        # استخراج الكيانات من جميع المستندات المرتبطة
        for doc in documents:
            doc_entities = self.extract_entities_from_text(f"{doc.title} {doc.content}")
            all_entities.update(doc_entities)
        
        # استخراج الكيانات من عنوان ووصف الحدث
        event_entities = self.extract_entities_from_text(f"{event.title} {event.description}")
        all_entities.update(event_entities)
        
        # تحديث الحدث بالكيانات المرتبطة
        event.entities = list(all_entities)
        
        return event
    
    def find_related_documents(self, event: Event, all_documents: List[Document], 
                             similarity_threshold: float = 0.3) -> List[str]:
        """
        العثور على المستندات ذات الصلة بالحدث
        """
        related_doc_ids = set(event.documents)  # المستندات الموجودة بالفعل
        
        event_text = f"{event.title} {event.description}"
        
        for doc in all_documents:
            # تخطي المستندات الموجودة بالفعل
            if doc.id in related_doc_ids:
                continue
            
            doc_text = f"{doc.title} {doc.content[:500]}"
            
            # حساب التشابه
            similarity = self.calculate_text_similarity(event_text, doc_text)
            
            if similarity >= similarity_threshold:
                related_doc_ids.add(doc.id)
        
        return list(related_doc_ids)
    
    def calculate_text_similarity(self, text1: str, text2: str) -> float:
        """
        حساب التشابه النصي البسيط
        """
        import re
        from collections import Counter
        
        def preprocess(text):
            text = re.sub(r'[^\u0600-\u06FF\s]', ' ', text)
            text = text.lower()
            words = text.split()
            stop_words = {
                'في', 'من', 'على', 'إلى', 'عن', 'أن', 'إن', 'هذا', 'هذه', 
                'ذلك', 'التي', 'الذي', 'كان', 'كانت', 'و', 'أو', 'لكن'
            }
            words = [w for w in words if len(w) > 2 and w not in stop_words]
            return words
        
        words1 = preprocess(text1)
        words2 = preprocess(text2)
        
        if not words1 or not words2:
            return 0.0
        
        intersection = set(words1) & set(words2)
        union = set(words1) | set(words2)
        
        return len(intersection) / len(union) if union else 0.0
    
    def enhance_event_with_intelligence(self, event: Event, documents: List[Document]) -> Event:
        """
        تعزيز الحدث بالذكاء من خلال الربط المتقدم
        """
        # ربط الكيانات
        event = self.link_entities_to_event(event, documents)
        
        # تحسين الوصف بالمعلومات من الكيانات
        if event.entities:
            entity_summary = f"الكيانات المرتبطة: {', '.join(event.entities[:5])}"
            if len(event.entities) > 5:
                entity_summary += f" (+{len(event.entities) - 5} كيان آخر)"
            
            event.description += f"\n\n{entity_summary}"
        
        # تحديث metadata
        event.metadata.update({
            "entity_count": len(event.entities),
            "intelligence_enhanced": True,
            "linked_documents": len(event.documents)
        })
        
        return event

class DuplicateDetector:
    """
    كاشف ومنع الأحداث المتكررة
    """
    
    def __init__(self, duplicate_threshold: float = 0.85):
        """
        تهيئة كاشف التكرار
        
        Args:
            duplicate_threshold: عتبة التكرار (0.85 = 85% تشابه = تكرار)
        """
        self.duplicate_threshold = duplicate_threshold
    
    def calculate_event_similarity(self, event1: Event, event2: Event) -> float:
        """
        حساب التشابه بين حدثين
        """
        # تشابه العناوين
        title_sim = self.calculate_text_similarity(event1.title, event2.title)
        
        # تشابه الأوصاف
        desc_sim = self.calculate_text_similarity(event1.description, event2.description)
        
        # تشابه الكيانات
        entity_sim = self.calculate_entity_similarity(event1.entities, event2.entities)
        
        # تشابه زمني (إذا كانا قريبين زمنياً)
        time_sim = self.calculate_temporal_event_similarity(event1.first_seen, event2.first_seen)
        
        # التشابه الإجمالي = متوسط مرجح
        return (title_sim * 0.4) + (desc_sim * 0.3) + (entity_sim * 0.2) + (time_sim * 0.1)
    
    def calculate_text_similarity(self, text1: str, text2: str) -> float:
        """
        حساب التشابه النصي البسيط
        """
        import re
        from collections import Counter
        
        def preprocess(text):
            text = re.sub(r'[^\u0600-\u06FF\s]', ' ', text)
            text = text.lower()
            words = text.split()
            stop_words = {
                'في', 'من', 'على', 'إلى', 'عن', 'أن', 'إن', 'هذا', 'هذه', 
                'ذلك', 'التي', 'الذي', 'كان', 'كانت', 'و', 'أو', 'لكن'
            }
            words = [w for w in words if len(w) > 2 and w not in stop_words]
            return words
        
        words1 = preprocess(text1)
        words2 = preprocess(text2)
        
        if not words1 or not words2:
            return 0.0
        
        intersection = set(words1) & set(words2)
        union = set(words1) | set(words2)
        
        return len(intersection) / len(union) if union else 0.0
    
    def calculate_entity_similarity(self, entities1: List[str], entities2: List[str]) -> float:
        """
        حساب التشابه بين قوائم الكيانات
        """
        if not entities1 and not entities2:
            return 1.0
        if not entities1 or not entities2:
            return 0.0
        
        set1 = set(entities1)
        set2 = set(entities2)
        
        intersection = set1 & set2
        union = set1 | set2
        
        return len(intersection) / len(union) if union else 0.0
    
    def calculate_temporal_event_similarity(self, date1: datetime, date2: datetime) -> float:
        """
        حساب التشابه الزمني بين حدثين
        """
        time_diff = abs((date1 - date2).total_seconds())
        
        # الأحداث في نفس اليوم = تشابه كامل
        if time_diff < 86400:  # أقل من 24 ساعة
            return 1.0
        # نفس الأسبوع = تشابه متوسط
        elif time_diff < 604800:  # أقل من أسبوع
            return 0.7
        # نفس الشهر = تشابه قليل
        elif time_diff < 2592000:  # أقل من شهر
            return 0.3
        else:
            return 0.1
    
    def find_duplicates(self, new_events: List[Event], existing_events: List[Event]) -> List[Event]:
        """
        العثور على الأحداث المتكررة وإزالة التكرارات
        """
        if not new_events:
            return []
        
        if not existing_events:
            return new_events
        
        unique_events = []
        
        for new_event in new_events:
            is_duplicate = False
            
            for existing_event in existing_events:
                similarity = self.calculate_event_similarity(new_event, existing_event)
                
                if similarity >= self.duplicate_threshold:
                    # هذا حدث متكرر - دمج المعلومات إذا لزم الأمر
                    is_duplicate = True
                    
                    # إذا كان الحدث الجديد أفضل (أعلى score أو أحدث)
                    if (new_event.trend_score > existing_event.trend_score * 1.2 or 
                        new_event.last_updated > existing_event.last_updated):
                        
                        # يمكن تحديث الحدث الموجود أو إضافة الحدث الجديد
                        # في هذه الحالة سنضيف الحدث الجديد ونحتفظ بالقديم
                        pass
                    
                    break
            
            if not is_duplicate:
                unique_events.append(new_event)
        
        return unique_events
    
    def merge_similar_events(self, events: List[Event]) -> List[Event]:
        """
        دمج الأحداث المتشابهة داخل نفس القائمة
        """
        if not events:
            return []
        
        merged_events = []
        used_indices = set()
        
        for i, event1 in enumerate(events):
            if i in used_indices:
                continue
            
            similar_events = [event1]
            used_indices.add(i)
            
            # البحث عن أحداث متشابهة
            for j, event2 in enumerate(events[i+1:], start=i+1):
                if j in used_indices:
                    continue
                
                similarity = self.calculate_event_similarity(event1, event2)
                if similarity >= self.duplicate_threshold:
                    similar_events.append(event2)
                    used_indices.add(j)
            
            if len(similar_events) == 1:
                # حدث واحد فقط
                merged_events.append(event1)
            else:
                # دمج الأحداث المتشابهة
                merged_event = self.merge_events(similar_events)
                merged_events.append(merged_event)
        
        return merged_events
    
    def merge_events(self, events: List[Event]) -> Event:
        """
        دمج عدة أحداث متشابهة في حدث واحد
        """
        if not events:
            return None
        if len(events) == 1:
            return events[0]
        
        # اختيار أفضل عنوان
        titles = [event.title for event in events]
        best_title = max(titles, key=len)  # الأطول أو الأكثر تفصيلاً
        
        # دمج الأوصاف
        descriptions = [event.description for event in events]
        merged_description = " | ".join(descriptions[:3])  # أول 3 أوصاف
        
        # دمج الكيانات
        all_entities = set()
        for event in events:
            all_entities.update(event.entities)
        merged_entities = list(all_entities)
        
        # دمج المستندات
        all_documents = set()
        for event in events:
            all_documents.update(event.documents)
        merged_documents = list(all_documents)
        
        # التواريخ
        first_seen = min(event.first_seen for event in events)
        last_updated = max(event.last_updated for event in events)
        
        # أعلى trend_score
        max_score = max(event.trend_score for event in events)
        
        # تحديد الفئة الرئيسية
        categories = [event.category for event in events if event.category]
        category = max(set(categories), key=categories.count) if categories else ""
        
        # إنشاء الحدث المدمج
        merged_event = Event(
            title=best_title,
            description=merged_description,
            category=category,
            entities=merged_entities,
            documents=merged_documents,
            first_seen=first_seen,
            last_updated=last_updated,
            trend_score=max_score,
            metadata={
                "merged_from": len(events),
                "original_events": [event.title for event in events],
                "merge_timestamp": datetime.utcnow().isoformat()
            }
        )
        
        return merged_event

class EventScorer:
    """
    نظام احتساب نقاط أهمية الأحداث (0-100)
    """
    
    def __init__(self):
        # أوزان كل عامل في التقييم
        self.weights = {
            'sources': 0.25,    # 25% لعدد المصادر
            'entities': 0.30,   # 30% للكيانات
            'recency': 0.20,    # 20% للحداثة
            'spike': 0.25       # 25% لسرعة الانتشار
        }
    
    def calculate_event_score(self, event: Event, all_documents: List[Document]) -> float:
        """
        حساب نقاط الحدث الإجمالية
        """
        sources_score = self.score_sources(event, all_documents)
        entities_score = self.score_entities(event)
        recency_score = self.score_recency(event)
        spike_score = self.score_spike(event, all_documents)
        
        # حساب المتوسط المرجح
        total_score = (
            sources_score * self.weights['sources'] +
            entities_score * self.weights['entities'] +
            recency_score * self.weights['recency'] +
            spike_score * self.weights['spike']
        )
        
        return round(total_score, 2)
    
    def score_sources(self, event: Event, all_documents: List[Document]) -> float:
        """
        احتساب نقاط المصادر (0-100)
        
        منطق: المزيد من المصادر = أهمية أعلى
        - 1 مصدر = 10 نقاط
        - 5 مصادر = 50 نقطة  
        - 20+ مصدر = 100 نقطة
        """
        sources = len(set(doc.source for doc in all_documents 
                          if doc.id in event.documents))
        
        if sources <= 1:
            return 10
        elif sources <= 3:
            return 25
        elif sources <= 5:
            return 50
        elif sources <= 10:
            return 75
        else:
            return 100
    
    def score_entities(self, event: Event) -> float:
        """
        احتساب نقاط الكيانات (0-100)
        
        منطق: الكيانات الحساسة تزيد الأهمية
        - شخصيات مهمة: +20 نقطة
        - منظمات إرهابية: +25 نقطة
        - دول وأماكن حساسة: +15 نقطة
        """
        entities = event.entities
        base_score = min(len(entities) * 5, 30)  # أساسي حسب العدد
        
        # نقاط إضافية للكيانات الحساسة
        sensitive_entities = {
            'terrorism': ['داعش', 'النصرة', 'القاعدة', 'حزب الله', 'حماس'],
            'governments': ['وزارة الدفاع', 'وزارة الخارجية', 'رئيس', 'وزير'],
            'countries': ['سوريا', 'العراق', 'لبنان', 'الأردن', 'مصر', 'السعودية']
        }
        
        bonus_score = 0
        for entity in entities:
            entity_lower = entity.lower()
            if any(term in entity_lower for term in sensitive_entities['terrorism']):
                bonus_score += 25
            elif any(term in entity_lower for term in sensitive_entities['governments']):
                bonus_score += 20
            elif any(term in entity_lower for term in sensitive_entities['countries']):
                bonus_score += 15
        
        total_score = base_score + bonus_score
        return min(total_score, 100)
    
    def score_recency(self, event: Event) -> float:
        """
        احتساب نقاط الحداثة (0-100)
        
        منطق: الأحدث أفضل
        - أقل من ساعة = 100 نقطة
        - أقل من يوم = 80 نقطة
        - أقل من أسبوع = 50 نقطة
        - أقدم = نقاط أقل
        """
        from datetime import datetime
        
        hours_old = (datetime.now() - event.last_updated).total_seconds() / 3600
        
        if hours_old <= 1:
            return 100
        elif hours_old <= 6:
            return 90
        elif hours_old <= 24:
            return 80
        elif hours_old <= 72:
            return 60
        elif hours_old <= 168:  # أسبوع
            return 40
        elif hours_old <= 720:  # شهر
            return 20
        else:
            return 5
    
    def score_spike(self, event: Event, all_documents: List[Document]) -> float:
        """
        احتساب نقاط سرعة الانتشار (Spike) (0-100)
        
        منطق: قياس زيادة مفاجئة في التغطية
        - حساب متوسط التغطية الساعية
        - مقارنة مع الساعات الأخيرة
        """
        from datetime import datetime, timedelta
        from collections import defaultdict
        
        # تجميع المستندات حسب الساعة
        hourly_counts = defaultdict(int)
        for doc in all_documents:
            if doc.id in event.documents:
                hour = doc.published_at.replace(minute=0, second=0, microsecond=0)
                hourly_counts[hour] += 1
        
        if not hourly_counts:
            return 0
        
        # حساب المتوسطات
        recent_hours = [datetime.now().replace(minute=0, second=0, microsecond=0) - timedelta(hours=i) 
                       for i in range(6)]  # آخر 6 ساعات
        
        recent_avg = sum(hourly_counts.get(hour, 0) for hour in recent_hours) / len(recent_hours)
        older_hours = [datetime.now().replace(minute=0, second=0, microsecond=0) - timedelta(hours=i) 
                      for i in range(6, 24)]  # 6-24 ساعة مضت
        
        older_avg = sum(hourly_counts.get(hour, 0) for hour in older_hours) / max(len(older_hours), 1)
        
        if older_avg == 0:
            return 100 if recent_avg > 0 else 0
        
        spike_ratio = recent_avg / older_avg
        
        # تحويل نسبة الزيادة لنقاط
        if spike_ratio >= 5:
            return 100  # زيادة 5x = spike هائل
        elif spike_ratio >= 3:
            return 80   # زيادة 3x = spike كبير
        elif spike_ratio >= 2:
            return 60   # زيادة 2x = spike متوسط
        elif spike_ratio >= 1.5:
            return 40   # زيادة 1.5x = spike صغير
        else:
            return 10   # لا spike