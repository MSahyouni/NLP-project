"""
Failed URLs Cache
Dead-letter/Fail cache لتجنب إعادة محاولة URLs الفاشلة

سيناريو 2 & 3: حجم كبير
"""

import logging
import time
from typing import Dict, Optional
from collections import defaultdict

logger = logging.getLogger(__name__)


class FailedUrlsCache:
    """
    Cache للـ URLs الفاشلة مع TTL
    
    إذا فشل URL 3 مرات خلال نافذة قصيرة → skip مؤقتًا
    """
    
    def __init__(self, failure_threshold: int = 3, ttl_seconds: int = 21600):
        """
        تهيئة Failed URLs Cache
        
        Args:
            failure_threshold: عدد مرات الفشل قبل التخطي (افتراضي: 3)
            ttl_seconds: مدة التخطي بالثواني (افتراضي: 6 ساعات = 21600)
        """
        self.failure_threshold = failure_threshold
        self.ttl_seconds = ttl_seconds
        
        # {url: [timestamps]}
        self.failure_history: Dict[str, list] = defaultdict(list)
        
        # {url: skip_until_timestamp}
        self.skipped_urls: Dict[str, float] = {}
    
    def record_failure(self, url: str):
        """تسجيل فشل URL"""
        now = time.time()
        self.failure_history[url].append(now)
        
        # تنظيف timestamps القديمة (أقدم من TTL)
        cutoff = now - self.ttl_seconds
        self.failure_history[url] = [
            ts for ts in self.failure_history[url] if ts > cutoff
        ]
        
        # إذا تجاوز العتبة، ضع في skipped
        if len(self.failure_history[url]) >= self.failure_threshold:
            self.skipped_urls[url] = now + self.ttl_seconds
            logger.debug(
                f"⏭️  URL تم تخطيه مؤقتًا (فشل {len(self.failure_history[url])} مرات): {url[:80]}"
            )
    
    def record_success(self, url: str):
        """تسجيل نجاح URL (إزالة من cache)"""
        if url in self.failure_history:
            del self.failure_history[url]
        if url in self.skipped_urls:
            del self.skipped_urls[url]
    
    def should_skip(self, url: str) -> bool:
        """
        تحديد ما إذا كان يجب تخطي URL
        
        Returns:
            True إذا كان يجب التخطي
        """
        now = time.time()
        
        # فحص skipped_urls
        if url in self.skipped_urls:
            if now < self.skipped_urls[url]:
                return True
            else:
                # انتهت مدة التخطي
                del self.skipped_urls[url]
                # إزالة من history أيضاً
                if url in self.failure_history:
                    del self.failure_history[url]
        
        return False
    
    def cleanup(self):
        """تنظيف cache من URLs المنتهية"""
        now = time.time()
        
        # تنظيف skipped_urls المنتهية
        expired = [
            url for url, skip_until in self.skipped_urls.items()
            if now >= skip_until
        ]
        for url in expired:
            del self.skipped_urls[url]
            if url in self.failure_history:
                del self.failure_history[url]
        
        # تنظيف failure_history القديم
        cutoff = now - self.ttl_seconds
        for url in list(self.failure_history.keys()):
            self.failure_history[url] = [
                ts for ts in self.failure_history[url] if ts > cutoff
            ]
            if not self.failure_history[url]:
                del self.failure_history[url]


# Singleton instance
_failed_urls_cache: Optional[FailedUrlsCache] = None


def get_failed_urls_cache(
    failure_threshold: int = 3,
    ttl_seconds: int = 21600
) -> FailedUrlsCache:
    """
    الحصول على مثيل FailedUrlsCache (Singleton)
    
    Args:
        failure_threshold: عدد مرات الفشل قبل التخطي
        ttl_seconds: مدة التخطي بالثواني
        
    Returns:
        FailedUrlsCache instance
    """
    global _failed_urls_cache
    
    if _failed_urls_cache is None:
        _failed_urls_cache = FailedUrlsCache(failure_threshold, ttl_seconds)
    
    return _failed_urls_cache
