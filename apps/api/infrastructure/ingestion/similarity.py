"""
Similarity Detection
كشف التشابه بين النصوص
"""

import logging
import math
from typing import List, Dict, Set
from collections import Counter
from core.ingestion.content_normalizer import ContentNormalizer

logger = logging.getLogger(__name__)


class SimilarityCalculator:
    """حاسبة التشابه بين النصوص (مع Caching للأداء)"""
    
    def __init__(self, cache_size: int = 1000):
        """
        تهيئة حاسبة التشابه
        
        Args:
            cache_size: حجم Cache (عدد النتائج المخزنة)
        """
        self.normalizer = ContentNormalizer()
        
        # Cache للـ TF-IDF vectors (لتجنب إعادة الحساب)
        from functools import lru_cache
        self._tfidf_cache = {}
        self._normalized_cache = {}
        self.cache_size = cache_size
    
    def jaccard_similarity(self, text1: str, text2: str) -> float:
        """
        حساب Jaccard Similarity بين نصين (مع Caching)
        
        Args:
            text1: النص الأول
            text2: النص الثاني
            
        Returns:
            درجة التشابه (0.0 - 1.0)
        """
        # استخدام Cache للتطبيع
        cache_key1 = hash(text1)
        cache_key2 = hash(text2)
        
        if cache_key1 not in self._normalized_cache:
            normalized1 = self.normalizer.normalize_for_similarity(text1)
            self._normalized_cache[cache_key1] = normalized1
            # تنظيف Cache إذا تجاوز الحجم
            if len(self._normalized_cache) > self.cache_size:
                # حذف أقدم 20%
                keys_to_remove = list(self._normalized_cache.keys())[:int(self.cache_size * 0.2)]
                for key in keys_to_remove:
                    del self._normalized_cache[key]
        else:
            normalized1 = self._normalized_cache[cache_key1]
        
        if cache_key2 not in self._normalized_cache:
            normalized2 = self.normalizer.normalize_for_similarity(text2)
            self._normalized_cache[cache_key2] = normalized2
            if len(self._normalized_cache) > self.cache_size:
                keys_to_remove = list(self._normalized_cache.keys())[:int(self.cache_size * 0.2)]
                for key in keys_to_remove:
                    del self._normalized_cache[key]
        else:
            normalized2 = self._normalized_cache[cache_key2]
        
        # تحويل إلى مجموعات كلمات
        words1 = set(normalized1.split())
        words2 = set(normalized2.split())
        
        if not words1 or not words2:
            return 0.0
        
        intersection = words1.intersection(words2)
        union = words1.union(words2)
        
        if not union:
            return 0.0
        
        return len(intersection) / len(union)
    
    def cosine_similarity(self, text1: str, text2: str) -> float:
        """
        حساب Cosine Similarity بين نصين
        
        Args:
            text1: النص الأول
            text2: النص الثاني
            
        Returns:
            درجة التشابه (0.0 - 1.0)
        """
        # تطبيع النصوص
        normalized1 = self.normalizer.normalize_for_similarity(text1)
        normalized2 = self.normalizer.normalize_for_similarity(text2)
        
        # تحويل إلى قوائم كلمات
        words1 = normalized1.split()
        words2 = normalized2.split()
        
        if not words1 or not words2:
            return 0.0
        
        # حساب التكرار
        counter1 = Counter(words1)
        counter2 = Counter(words2)
        
        # جميع الكلمات الفريدة
        all_words = set(words1 + words2)
        
        # حساب المتجهات
        vector1 = [counter1.get(word, 0) for word in all_words]
        vector2 = [counter2.get(word, 0) for word in all_words]
        
        # حساب Cosine Similarity
        dot_product = sum(a * b for a, b in zip(vector1, vector2))
        magnitude1 = math.sqrt(sum(a * a for a in vector1))
        magnitude2 = math.sqrt(sum(a * a for a in vector2))
        
        if magnitude1 == 0 or magnitude2 == 0:
            return 0.0
        
        return dot_product / (magnitude1 * magnitude2)
    
    def tf_idf_similarity(self, text1: str, text2: str, corpus: List[str] = None) -> float:
        """
        حساب TF-IDF Similarity بين نصين
        
        Args:
            text1: النص الأول
            text2: النص الثاني
            corpus: مجموعة نصوص للـ IDF (اختياري)
            
        Returns:
            درجة التشابه (0.0 - 1.0)
        """
        # تطبيع النصوص
        normalized1 = self.normalizer.normalize_for_similarity(text1)
        normalized2 = self.normalizer.normalize_for_similarity(text2)
        
        # تحويل إلى قوائم كلمات
        words1 = normalized1.split()
        words2 = normalized2.split()
        
        if not words1 or not words2:
            return 0.0
        
        # حساب TF (Term Frequency)
        def calculate_tf(words: List[str]) -> Dict[str, float]:
            counter = Counter(words)
            total = len(words)
            return {word: count / total for word, count in counter.items()}
        
        tf1 = calculate_tf(words1)
        tf2 = calculate_tf(words2)
        
        # حساب IDF (Inverse Document Frequency)
        if corpus:
            # تطبيع جميع النصوص في corpus
            normalized_corpus = [
                self.normalizer.normalize_for_similarity(text) 
                for text in corpus
            ]
            all_words = set(words1 + words2)
            idf = {}
            for word in all_words:
                doc_count = sum(1 for doc in normalized_corpus if word in doc.split())
                idf[word] = math.log((len(corpus) + 1) / (doc_count + 1))
        else:
            # استخدام IDF مبسط (بدون corpus)
            all_words = set(words1 + words2)
            idf = {word: 1.0 for word in all_words}
        
        # حساب TF-IDF vectors
        def calculate_tfidf(tf: Dict[str, float], words: Set[str]) -> Dict[str, float]:
            return {word: tf.get(word, 0) * idf.get(word, 1.0) for word in words}
        
        all_words = set(words1 + words2)
        tfidf1 = calculate_tfidf(tf1, all_words)
        tfidf2 = calculate_tfidf(tf2, all_words)
        
        # حساب Cosine Similarity للـ TF-IDF vectors
        vector1 = [tfidf1.get(word, 0) for word in all_words]
        vector2 = [tfidf2.get(word, 0) for word in all_words]
        
        dot_product = sum(a * b for a, b in zip(vector1, vector2))
        magnitude1 = math.sqrt(sum(a * a for a in vector1))
        magnitude2 = math.sqrt(sum(a * a for a in vector2))
        
        if magnitude1 == 0 or magnitude2 == 0:
            return 0.0
        
        return dot_product / (magnitude1 * magnitude2)
    
    def calculate_similarity(
        self,
        text1: str,
        text2: str,
        method: str = 'jaccard',
        corpus: List[str] = None
    ) -> float:
        """
        حساب التشابه بين نصين باستخدام طريقة محددة
        
        Args:
            text1: النص الأول
            text2: النص الثاني
            method: طريقة الحساب ('jaccard', 'cosine', 'tfidf')
            corpus: مجموعة نصوص للـ TF-IDF (اختياري)
            
        Returns:
            درجة التشابه (0.0 - 1.0)
        """
        if method == 'jaccard':
            return self.jaccard_similarity(text1, text2)
        elif method == 'cosine':
            return self.cosine_similarity(text1, text2)
        elif method == 'tfidf':
            return self.tf_idf_similarity(text1, text2, corpus)
        else:
            logger.warning(f"طريقة غير معروفة: {method}. استخدام Jaccard كبديل")
            return self.jaccard_similarity(text1, text2)
    
    def calculate_weighted_similarity(
        self,
        title1: str,
        content1: str,
        title2: str,
        content2: str,
        title_weight: float = 0.6,
        content_weight: float = 0.4,
        method: str = 'jaccard'
    ) -> float:
        """
        حساب التشابه المرجح (العنوان + المحتوى)
        
        Args:
            title1: عنوان النص الأول
            content1: محتوى النص الأول
            title2: عنوان النص الثاني
            content2: محتوى النص الثاني
            title_weight: وزن العنوان (افتراضي: 0.6)
            content_weight: وزن المحتوى (افتراضي: 0.4)
            method: طريقة الحساب
            
        Returns:
            درجة التشابه المرجحة (0.0 - 1.0)
        """
        # حساب تشابه العنوان
        title_sim = self.calculate_similarity(title1, title2, method)
        
        # حساب تشابه المحتوى (أول 500 حرف)
        content1_short = content1[:500] if len(content1) > 500 else content1
        content2_short = content2[:500] if len(content2) > 500 else content2
        content_sim = self.calculate_similarity(content1_short, content2_short, method)
        
        # المتوسط المرجح
        weighted_sim = (title_sim * title_weight) + (content_sim * content_weight)
        
        return weighted_sim
