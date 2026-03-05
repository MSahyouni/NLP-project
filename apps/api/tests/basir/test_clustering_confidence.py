"""
اختبارات Clustering و Confidence Score
"""

import pytest
from datetime import datetime, timedelta
from core.events.clustering import EventClustering
from core.events.event_engine import EventEngine, get_event_engine
from core.storage.models import Document, Event


class TestClustering:
    """اختبارات Clustering"""
    
    def test_time_bucket_clustering(self):
        """اختبار التجميع حسب Bucket زمني"""
        clustering = EventClustering(similarity_threshold=0.6)
        
        # إنشاء مستندات في buckets زمنية مختلفة
        now = datetime.now()
        docs = [
            Document(
                id=f"doc_{i}",
                title=f"حدث {i}",
                content=f"محتوى الحدث {i}",
                source=f"source_{i % 3}",
                source_url=f"http://example.com/{i}",
                published_at=now - timedelta(hours=i * 7),  # كل 7 ساعات
                language="ar"
            )
            for i in range(10)
        ]
        
        clusters = clustering._cluster_by_similarity(docs)
        
        # يجب أن يكون هناك على الأقل cluster واحد
        assert len(clusters) > 0
        assert all(len(cluster) > 0 for cluster in clusters)
    
    def test_event_type_clustering(self):
        """اختبار التجميع حسب نوع الحدث"""
        clustering = EventClustering(similarity_threshold=0.6)
        
        now = datetime.now()
        docs = [
            Document(
                id=f"doc_{i}",
                title=f"حدث {i}",
                content=f"محتوى الحدث {i}",
                source=f"source_{i % 2}",
                source_url=f"http://example.com/{i}",
                published_at=now - timedelta(hours=i),
                language="ar",
                metadata={"event_type": "MILITARY" if i < 5 else "POLITICAL"}
            )
            for i in range(10)
        ]
        
        # تجميع حسب نوع الحدث
        type_groups = clustering._group_by_event_type(docs)
        
        # يجب أن يكون هناك على الأقل نوعين مختلفين
        assert len(type_groups) >= 2
    
    def test_location_clustering(self):
        """اختبار التجميع حسب الموقع"""
        clustering = EventClustering(similarity_threshold=0.6)
        
        now = datetime.now()
        locations = ["دمشق", "حلب", "دمشق", "حلب", "بيروت"]
        
        docs = [
            Document(
                id=f"doc_{i}",
                title=f"حدث في {locations[i]}",
                content=f"محتوى الحدث {i}",
                source=f"source_{i}",
                source_url=f"http://example.com/{i}",
                published_at=now - timedelta(hours=i),
                language="ar",
                metadata={
                    "entities": [
                        {"text": locations[i], "label": "LOCATION"}
                    ]
                }
            )
            for i in range(len(locations))
        ]
        
        # تجميع حسب الموقع
        location_groups = clustering._group_by_location(docs)
        
        # يجب أن يكون هناك على الأقل موقعين مختلفين
        assert len(location_groups) >= 2
    
    def test_entity_similarity(self):
        """اختبار حساب التشابه بناءً على الكيانات"""
        clustering = EventClustering()
        
        doc1 = Document(
            id="doc1",
            title="حدث عن سوريا",
            content="محتوى عن سوريا",
            source="source1",
            source_url="http://example.com/1",
            published_at=datetime.now(),
            language="ar",
            metadata={
                "entities": [
                    {"text": "سوريا", "label": "LOCATION"},
                    {"text": "دمشق", "label": "LOCATION"}
                ]
            }
        )
        
        doc2 = Document(
            id="doc2",
            title="حدث عن سوريا",
            content="محتوى عن سوريا",
            source="source2",
            source_url="http://example.com/2",
            published_at=datetime.now(),
            language="ar",
            metadata={
                "entities": [
                    {"text": "سوريا", "label": "LOCATION"},
                    {"text": "حلب", "label": "LOCATION"}
                ]
            }
        )
        
        similarity = clustering._calculate_entity_similarity(doc1, doc2)
        
        # يجب أن يكون هناك تشابه (لأنهما يتشاركان "سوريا")
        assert similarity > 0.0
        assert similarity <= 1.0
    
    def test_keyword_similarity(self):
        """اختبار حساب التشابه بناءً على الكلمات المفتاحية"""
        clustering = EventClustering()
        
        doc1 = Document(
            id="doc1",
            title="هجوم عسكري في سوريا",
            content="حدث هجوم عسكري كبير في سوريا",
            source="source1",
            source_url="http://example.com/1",
            published_at=datetime.now(),
            language="ar"
        )
        
        doc2 = Document(
            id="doc2",
            title="هجوم عسكري في العراق",
            content="حدث هجوم عسكري كبير في العراق",
            source="source2",
            source_url="http://example.com/2",
            published_at=datetime.now(),
            language="ar"
        )
        
        similarity = clustering._calculate_keyword_similarity(doc1, doc2)
        
        # يجب أن يكون هناك تشابه (لأنهما يتشاركان "هجوم" و "عسكري")
        assert similarity > 0.0
        assert similarity <= 1.0
    
    def test_full_clustering_pipeline(self):
        """اختبار Pipeline التجميع الكامل"""
        clustering = EventClustering(similarity_threshold=0.5)
        
        now = datetime.now()
        docs = [
            Document(
                id=f"doc_{i}",
                title=f"حدث {i % 3}",  # 3 أحداث مختلفة
                content=f"محتوى الحدث {i % 3}",
                source=f"source_{i % 2}",
                source_url=f"http://example.com/{i}",
                published_at=now - timedelta(hours=i),
                language="ar",
                metadata={
                    "event_type": "MILITARY" if i < 5 else "POLITICAL",
                    "entities": [
                        {"text": "سوريا", "label": "LOCATION"}
                    ]
                }
            )
            for i in range(10)
        ]
        
        events = clustering.cluster_documents(docs)
        
        # يجب أن يكون هناك على الأقل حدث واحد
        assert len(events) > 0
        
        # كل حدث يجب أن يحتوي على مستندات
        for event in events:
            assert len(event.documents) > 0
            assert event.title
            assert event.first_seen
            assert event.last_updated


class TestConfidenceScore:
    """اختبارات Confidence Score"""
    
    def test_basic_confidence_score(self):
        """اختبار حساب Confidence Score الأساسي"""
        engine = EventEngine()
        
        confidence = engine.calculate_confidence_score(
            source_count=5,
            source_trust_scores=[0.8, 0.9, 0.7, 0.85, 0.75]
        )
        
        assert 0.0 <= confidence <= 1.0
        assert confidence > 0.5  # مع 5 مصادر و trust scores عالية
    
    def test_confidence_with_recency(self):
        """اختبار Confidence Score مع عامل الحداثة"""
        engine = EventEngine()
        
        # حدث حديث (ساعة واحدة)
        confidence_recent = engine.calculate_confidence_score(
            source_count=3,
            source_trust_scores=[0.7, 0.8, 0.75],
            recency_hours=1.0
        )
        
        # حدث قديم (أسبوع)
        confidence_old = engine.calculate_confidence_score(
            source_count=3,
            source_trust_scores=[0.7, 0.8, 0.75],
            recency_hours=168.0
        )
        
        # الحدث الحديث يجب أن يكون أعلى ثقة
        assert confidence_recent > confidence_old
        assert 0.0 <= confidence_recent <= 1.0
        assert 0.0 <= confidence_old <= 1.0
    
    def test_confidence_with_entity_consistency(self):
        """اختبار Confidence Score مع Entity Consistency"""
        engine = EventEngine()
        
        # حدث مع كيانات متسقة
        confidence_consistent = engine.calculate_confidence_score(
            source_count=4,
            source_trust_scores=[0.8, 0.85, 0.75, 0.8],
            recency_hours=6.0,
            entity_consistency=0.9  # اتساق عالي
        )
        
        # حدث مع كيانات غير متسقة
        confidence_inconsistent = engine.calculate_confidence_score(
            source_count=4,
            source_trust_scores=[0.8, 0.85, 0.75, 0.8],
            recency_hours=6.0,
            entity_consistency=0.2  # اتساق منخفض
        )
        
        # الحدث المتسق يجب أن يكون أعلى ثقة
        assert confidence_consistent > confidence_inconsistent
        assert 0.0 <= confidence_consistent <= 1.0
        assert 0.0 <= confidence_inconsistent <= 1.0
    
    def test_confidence_with_unique_sources(self):
        """اختبار Confidence Score مع المصادر الفريدة"""
        engine = EventEngine()
        
        # 5 مصادر فريدة
        confidence_unique = engine.calculate_confidence_score(
            source_count=5,
            source_trust_scores=[0.7, 0.8, 0.75, 0.7, 0.8],
            unique_sources=5
        )
        
        # 5 مصادر لكن 3 فريدة فقط
        confidence_duplicate = engine.calculate_confidence_score(
            source_count=5,
            source_trust_scores=[0.7, 0.8, 0.75, 0.7, 0.8],
            unique_sources=3
        )
        
        # المصادر الفريدة يجب أن تعطي ثقة أعلى
        assert confidence_unique > confidence_duplicate
        assert 0.0 <= confidence_unique <= 1.0
        assert 0.0 <= confidence_duplicate <= 1.0
    
    def test_entity_consistency_calculation(self):
        """اختبار حساب Entity Consistency"""
        engine = EventEngine()
        
        # مستندات مع كيانات متسقة
        documents_consistent = [
            {
                'id': 'doc1',
                'metadata': {
                    'entities': [
                        {'text': 'سوريا', 'label': 'LOCATION'},
                        {'text': 'دمشق', 'label': 'LOCATION'}
                    ]
                }
            },
            {
                'id': 'doc2',
                'metadata': {
                    'entities': [
                        {'text': 'سوريا', 'label': 'LOCATION'},
                        {'text': 'حلب', 'label': 'LOCATION'}
                    ]
                }
            }
        ]
        
        consistency = engine.calculate_entity_consistency(documents_consistent)
        
        # يجب أن يكون هناك اتساق (لأن "سوريا" تظهر في كلا المستندين)
        assert 0.0 <= consistency <= 1.0
        assert consistency > 0.0
    
    def test_full_confidence_calculation(self):
        """اختبار حساب Confidence Score الكامل"""
        engine = EventEngine()
        
        confidence = engine.calculate_confidence_score(
            source_count=5,
            source_trust_scores=[0.8, 0.9, 0.85, 0.75, 0.8],
            recency_hours=2.0,
            entity_consistency=0.85,
            unique_sources=5
        )
        
        # مع جميع العوامل الإيجابية، يجب أن تكون الثقة عالية
        assert 0.0 <= confidence <= 1.0
        assert confidence > 0.7


class TestIntegration:
    """اختبارات التكامل"""
    
    def test_clustering_with_confidence(self):
        """اختبار التجميع مع حساب Confidence Score"""
        clustering = EventClustering(similarity_threshold=0.5)
        engine = get_event_engine()
        
        now = datetime.now()
        docs = [
            Document(
                id=f"doc_{i}",
                title=f"حدث {i % 2}",
                content=f"محتوى الحدث {i % 2}",
                source=f"source_{i % 3}",
                source_url=f"http://example.com/{i}",
                published_at=now - timedelta(hours=i),
                language="ar",
                metadata={
                    "source_trust_score": 0.7 + (i % 3) * 0.1,
                    "entities": [
                        {"text": "سوريا", "label": "LOCATION"}
                    ]
                }
            )
            for i in range(10)
        ]
        
        events = clustering.cluster_documents(docs)
        
        # كل حدث يجب أن يحتوي على confidence_score
        for event in events:
            metadata = event.metadata or {}
            confidence = metadata.get('confidence_score')
            
            if confidence is not None:
                assert 0.0 <= confidence <= 1.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
