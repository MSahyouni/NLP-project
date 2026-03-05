"""
Unified Ingestion Manager
مدير موحد لجلب البيانات من جميع المصادر
"""

import logging
import time
from typing import List, Optional, Dict
from core.storage.models import Document
from core.ingestion.source_manager import SourceManager, SourceType, SourceTag
from core.ingestion.deduplication import DeduplicationEngine
from core.ingestion.connectors.rss_connector import RSSManager
from core.ingestion.connectors.web_scraper import WebScraper
from core.ingestion.connectors.twitter_connector import TwitterManager
from core.ingestion.metrics import get_metrics_collector, SourceMetrics
from core.ingestion.quality_gate import get_quality_gate
from core.ingestion.source_intelligence import get_source_intelligence
from core.sources.reliability import effective_trust_score
from configs.settings import settings

logger = logging.getLogger(__name__)


class UnifiedIngestionManager:
    """مدير موحد لجلب البيانات من جميع المصادر"""
    
    def __init__(self, settings_instance=None):
        """
        تهيئة Unified Ingestion Manager
        
        Args:
            settings_instance: إعدادات النظام (اختياري) - إذا تم توفيرها، سيتم استخدامها لتكوين المكونات
        """
        self.settings = settings_instance or settings
        self.source_manager = SourceManager()
        self.deduplication_engine = DeduplicationEngine(settings_instance=self.settings)
        self.quality_gate = get_quality_gate(settings=self.settings)
        # Source Intelligence Layer (سيناريو 3)
        tier_config = getattr(self.settings, "SOURCE_TIER_POLICIES", None)
        self.source_intelligence = get_source_intelligence(tier_config)
        logger.info("تم تهيئة Unified Ingestion Manager (مع Source Intelligence)")

    def _prepare_rss_feed_urls(self, feed_urls: List[str]) -> List[str]:
        """
        ترتيب/فلترة مصادر RSS حسب سياسات Source Intelligence.
        """
        if not feed_urls:
            return []

        unique_urls = list(dict.fromkeys([u for u in feed_urls if u and u.strip()]))
        min_priority = int(getattr(self.settings, "OSINT_MIN_SOURCE_PRIORITY", 1))
        max_feeds = int(getattr(self.settings, "RSS_MAX_FEEDS_PER_REFRESH", 0))
        allowed_tiers_raw = str(getattr(self.settings, "OSINT_ALLOWED_TIERS", "tier_1,tier_2,tier_3") or "")
        allowed_tiers = {t.strip().lower() for t in allowed_tiers_raw.split(",") if t.strip()}

        ranked = []
        for url in unique_urls:
            try:
                tier_obj = self.source_intelligence.get_tier(url)
                tier_name = tier_obj.value.lower()
                priority = int(self.source_intelligence.get_priority(url))
            except Exception:
                tier_name = "tier_3"
                priority = 1

            if allowed_tiers and tier_name not in allowed_tiers:
                continue
            if priority < min_priority:
                continue
            ranked.append((url, priority, tier_name))

        ranked.sort(key=lambda item: (item[1], item[0]), reverse=True)
        if max_feeds > 0:
            ranked = ranked[:max_feeds]

        selected = [url for (url, _, _) in ranked]
        logger.info(
            "📡 RSS Source Selection | input=%d selected=%d min_priority=%d tiers=%s max_feeds=%d",
            len(unique_urls),
            len(selected),
            min_priority,
            ",".join(sorted(allowed_tiers)) if allowed_tiers else "all",
            max_feeds,
        )
        return selected
    
    def fetch_from_rss(
        self,
        feed_urls: List[str],
        limit_per_feed: Optional[int] = None,
        source_tag: SourceTag = SourceTag.MEDIA,
        hours_back: int = 48
    ) -> List[Document]:
        """
        جلب البيانات من مصادر RSS
        
        Args:
            feed_urls: قائمة روابط RSS
            limit_per_feed: حد لكل feed
            source_tag: تصنيف المصدر
            
        Returns:
            قائمة المستندات (بعد إزالة المكررات)
        """
        try:
            selected_feed_urls = self._prepare_rss_feed_urls(feed_urls)
            if not selected_feed_urls:
                logger.warning("⚠️ لا توجد مصادر RSS بعد تطبيق سياسات OSINT")
                return []

            # تفعيل Source Intelligence (سيناريو 3)
            rss_manager = RSSManager(selected_feed_urls, use_source_intelligence=True)
            documents = rss_manager.fetch_all(limit_per_feed=limit_per_feed, hours_back=hours_back)
            
            # ربط المستندات بالمصادر
            for doc in documents:
                try:
                    source = self.source_manager.get_or_create_source(
                        name=doc.source,
                        url=doc.metadata.get('feed_url', ''),
                        source_type=SourceType.RSS,
                        source_tag=source_tag
                    )
                    # نسخ البيانات (source object لا يزال مربوط بـ session)
                    doc.metadata['source_id'] = source.id
                    doc.metadata['source_trust_score'] = effective_trust_score(source)
                except Exception as e:
                    logger.warning(f"⚠️  خطأ في ربط المصدر: {e}")
                    # استخدام قيم افتراضية
                    doc.metadata['source_id'] = None
                    doc.metadata['source_trust_score'] = 0.5
            
            # فحص الجودة (Data Quality Gate)
            quality_filtered_docs = []
            rejected_count = 0
            
            for doc in documents:
                quality_result = self.quality_gate.check_quality(
                    title=doc.title,
                    content=doc.content,
                    language=doc.language,
                    source_url=doc.source_url,
                    metadata=doc.metadata
                )
                
                # إضافة أعلام الجودة إلى metadata
                doc.metadata = self.quality_gate.add_quality_flags_to_metadata(
                    doc.metadata,
                    quality_result
                )
                
                # رفض المستندات السيئة
                if self.quality_gate.should_reject(quality_result):
                    rejected_count += 1
                    logger.debug(
                        f"❌ تم رفض مستند بسبب الجودة: {doc.title[:50]} "
                        f"(Flags: {[f.value for f in quality_result.flags]})"
                    )
                    continue
                
                quality_filtered_docs.append(doc)
            
            if rejected_count > 0:
                logger.info(f"🚫 تم رفض {rejected_count} مستند بسبب الجودة")
            
            # إزالة المكررات (باستخدام الإعدادات القابلة للتكوين)
            unique_docs, duplicate_count = self.deduplication_engine.check_and_mark_duplicates(
                quality_filtered_docs,
                similarity_threshold=getattr(self.settings, 'DEDUP_SIMILARITY_THRESHOLD', 0.85)
            )
            
            logger.info(
                f"✅ RSS: {len(unique_docs)} مستند فريد، "
                f"{duplicate_count} مكرر، {rejected_count} مرفوض"
            )
            return unique_docs
            
        except Exception as e:
            logger.error(f"❌ خطأ في جلب RSS: {e}")
            return []
    
    def fetch_from_web(
        self,
        urls: List[str],
        selectors: Optional[Dict[str, str]] = None,
        source_tag: SourceTag = SourceTag.MEDIA,
        limit_per_url: Optional[int] = None
    ) -> List[Document]:
        """
        جلب البيانات من صفحات الويب
        
        Args:
            urls: قائمة روابط الصفحات
            selectors: CSS selectors (اختياري)
            source_tag: تصنيف المصدر
            limit_per_url: حد لكل رابط
            
        Returns:
            قائمة المستندات (بعد إزالة المكررات)
        """
        try:
            all_documents = []
            
            for url in urls:
                scraper = WebScraper(
                    base_url=url,
                    selectors=selectors,
                    source_tag=source_tag
                )
                
                # جلب قائمة مقالات
                docs = scraper.scrape_list_page(url, limit=limit_per_url)
                all_documents.extend(docs)
                
                # ربط المستندات بالمصادر
                for doc in docs:
                    source = self.source_manager.get_or_create_source(
                        name=doc.source,
                        url=url,
                        source_type=SourceType.WEB,
                        source_tag=source_tag
                    )
                    doc.metadata['source_id'] = source.id
                    doc.metadata['source_trust_score'] = effective_trust_score(source)
            
            # إزالة المكررات
            unique_docs, duplicate_count = self.deduplication_engine.check_and_mark_duplicates(
                all_documents
            )
            
            logger.info(f"✅ Web: {len(unique_docs)} مستند فريد، {duplicate_count} مكرر")
            return unique_docs
            
        except Exception as e:
            logger.error(f"❌ خطأ في جلب Web: {e}")
            return []
    
    def fetch_from_twitter(
        self,
        usernames: List[str],
        source_tag: SourceTag = SourceTag.INDIVIDUAL,
        bearer_token: Optional[str] = None,
        limit_per_account: Optional[int] = None
    ) -> List[Document]:
        """
        جلب البيانات من Twitter/X
        
        Args:
            usernames: قائمة أسماء المستخدمين
            source_tag: تصنيف المصدر
            bearer_token: Twitter API Bearer Token (اختياري)
            limit_per_account: حد لكل حساب
            
        Returns:
            قائمة المستندات (بعد إزالة المكررات)
        """
        try:
            twitter_manager = TwitterManager(usernames, bearer_token=bearer_token)
            documents = twitter_manager.fetch_all(limit_per_account=limit_per_account)
            
            # ربط المستندات بالمصادر
            for doc in documents:
                username = doc.metadata.get('username', '')
                source = self.source_manager.get_or_create_source(
                    name=f"Twitter: @{username}",
                    url=f"https://twitter.com/{username}",
                    source_type=SourceType.TWITTER,
                    source_tag=source_tag
                )
                doc.metadata['source_id'] = source.id
                doc.metadata['source_trust_score'] = effective_trust_score(source)
            
            # إزالة المكررات
            unique_docs, duplicate_count = self.deduplication_engine.check_and_mark_duplicates(
                documents
            )
            
            logger.info(f"✅ Twitter: {len(unique_docs)} مستند فريد، {duplicate_count} مكرر")
            return unique_docs
            
        except Exception as e:
            logger.error(f"❌ خطأ في جلب Twitter: {e}")
            return []
    
    def fetch_all(
        self,
        rss_urls: Optional[List[str]] = None,
        web_urls: Optional[List[str]] = None,
        twitter_accounts: Optional[List[str]] = None,
        twitter_bearer_token: Optional[str] = None,
        limit_per_source: Optional[int] = None,
        hours_back: int = 12
    ) -> List[Document]:
        """
        جلب البيانات من جميع المصادر
        
        Args:
            rss_urls: قائمة روابط RSS
            web_urls: قائمة روابط صفحات الويب
            twitter_accounts: قائمة حسابات Twitter
            twitter_bearer_token: Twitter API Bearer Token
            limit_per_source: حد لكل مصدر
            
        Returns:
            قائمة جميع المستندات (بعد إزالة المكررات)
        """
        all_documents = []
        
        # جلب من RSS (من آخر 48 ساعة فقط)
        if rss_urls:
            docs = self.fetch_from_rss(rss_urls, limit_per_source, hours_back=hours_back)
            all_documents.extend(docs)
        
        # جلب من Web
        if web_urls:
            docs = self.fetch_from_web(web_urls, limit_per_url=limit_per_source)
            all_documents.extend(docs)
        
        # جلب من Twitter
        if twitter_accounts:
            # استخدام Bearer Token من settings إذا لم يتم توفيره
            bearer_token = twitter_bearer_token or settings.TWITTER_BEARER_TOKEN
            docs = self.fetch_from_twitter(
                twitter_accounts,
                bearer_token=bearer_token,
                limit_per_account=limit_per_source
            )
            all_documents.extend(docs)
        
        # إزالة المكررات النهائية (cross-source)
        unique_docs, duplicate_count = self.deduplication_engine.check_and_mark_duplicates(
            all_documents
        )
        
        logger.info(
            f"✅ إجمالي: {len(unique_docs)} مستند فريد، "
            f"{duplicate_count} مكرر (cross-source)"
        )
        
        return unique_docs
