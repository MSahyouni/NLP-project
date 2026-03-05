"""
Twitter/X Connector
موصل لجلب البيانات من Twitter/X (Read-only)
"""

import logging
from typing import List, Optional, Dict
from datetime import datetime
from core.storage.models import Document
from core.ingestion.source_manager import SourceType, SourceTag

logger = logging.getLogger(__name__)


class TwitterConnector:
    """موصل Twitter/X (Read-only)"""
    
    def __init__(
        self,
        username: str,
        source_tag: SourceTag = SourceTag.INDIVIDUAL,
        bearer_token: Optional[str] = None
    ):
        """
        تهيئة Twitter Connector
        
        Args:
            username: اسم المستخدم (مثل @username)
            source_tag: تصنيف المصدر
            bearer_token: Twitter API Bearer Token (اختياري)
        
        ملاحظة: هذا Connector يستخدم مصادر علنية فقط
        مثل: Twitter Web, RSS feeds من Twitter, أو Twitter API v2
        """
        self.username = username.lstrip('@')
        self.source_tag = source_tag
        self.bearer_token = bearer_token
        
        logger.info(f"تهيئة Twitter Connector: @{self.username}")
        logger.warning("⚠️  هذا Connector يستخدم مصادر علنية فقط")
    
    def fetch_tweets(
        self,
        limit: Optional[int] = None,
        use_public_api: bool = True
    ) -> List[Document]:
        """
        جلب التغريدات
        
        Args:
            limit: حد أقصى لعدد التغريدات
            use_public_api: استخدام API علني (افتراضي: True)
            
        Returns:
            قائمة المستندات
        
        ملاحظة: هذا Connector يستخدم مصادر علنية فقط:
        - Twitter Web (twitter.com/username)
        - RSS feeds من Twitter (إن وجدت)
        - Twitter API v2 (مع Bearer Token)
        """
        documents = []
        
        try:
            if use_public_api:
                if self.bearer_token:
                    # استخدام Twitter API v2
                    documents = self._fetch_from_api(limit)
                else:
                    # استخدام Twitter Web أو RSS
                    documents = self._fetch_from_public_source(limit)
            else:
                logger.warning("⚠️  استخدام Twitter API يتطلب Bearer Token")
                documents = []
            
            logger.info(f"✅ تم جلب {len(documents)} تغريدة من @{self.username}")
            return documents
            
        except Exception as e:
            logger.error(f"❌ خطأ في جلب تغريدات Twitter: {e}")
            return []
    
    def _fetch_from_api(self, limit: Optional[int] = None) -> List[Document]:
        """
        جلب التغريدات من Twitter API v2
        
        Args:
            limit: حد أقصى لعدد التغريدات
            
        Returns:
            قائمة المستندات
        """
        documents = []
        
        try:
            import requests
            
            # Twitter API v2 endpoint
            url = f"https://api.twitter.com/2/tweets/search/recent"
            
            headers = {
                "Authorization": f"Bearer {self.bearer_token}",
                "Content-Type": "application/json"
            }
            
            params = {
                "query": f"from:{self.username}",
                "max_results": min(limit or 10, 100),  # Twitter API limit
                "tweet.fields": "created_at,public_metrics,text"
            }
            
            response = requests.get(url, headers=headers, params=params, timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                tweets = data.get('data', [])
                
                for tweet in tweets:
                    doc = self.parse_tweet(tweet)
                    if doc:
                        documents.append(doc)
            else:
                logger.error(f"❌ Twitter API error: {response.status_code} - {response.text}")
                
        except Exception as e:
            logger.error(f"❌ خطأ في جلب من Twitter API: {e}")
        
        return documents
    
    def _fetch_from_public_source(self, limit: Optional[int] = None) -> List[Document]:
        """
        جلب التغريدات من مصدر علني (Twitter Web/RSS)
        
        Args:
            limit: حد أقصى لعدد التغريدات
            
        Returns:
            قائمة المستندات
        """
        documents = []
        
        try:
            # محاولة استخدام Twitter Web
            # ملاحظة: Twitter Web يتطلب JavaScript rendering
            web_url = f"https://twitter.com/{self.username}"
            
            logger.info(f"🔍 محاولة جلب من Twitter Web: {web_url}")
            logger.warning("⚠️  Twitter Web يتطلب JavaScript rendering - استخدم Selenium/Playwright")
            
            # بديل: استخدام RSS feed (إن وجد)
            # بعض الأدوات توفر RSS feeds من Twitter
            
            # حالياً، نعيد قائمة فارغة
            # يمكن تطوير هذا لاحقاً باستخدام Selenium/Playwright
            
        except Exception as e:
            logger.warning(f"⚠️  جلب من Twitter Web فشل: {e}")
            logger.info("💡 استخدم Selenium/Playwright أو Twitter API v2")
        
        return documents
    
    def parse_tweet(self, tweet_data: Dict) -> Optional[Document]:
        """
        تحليل تغريدة إلى Document
        
        Args:
            tweet_data: بيانات التغريدة
            
        Returns:
            Document object أو None
        """
        try:
            text = tweet_data.get('text', '')
            if not text or len(text) < 5:
                return None
            
            # استخراج العنوان (أول 100 حرف)
            title = text[:100] + "..." if len(text) > 100 else text
            content = text
            
            # استخراج التاريخ
            date_str = tweet_data.get('created_at', '')
            if date_str:
                try:
                    date = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
                except:
                    date = datetime.now()
            else:
                date = datetime.now()
            
            # استخراج المقاييس
            metrics = tweet_data.get('public_metrics', {})
            
            # إنشاء Document
            document = Document(
                title=title,
                content=content,
                source=f"Twitter: @{self.username}",
                source_url=f"https://twitter.com/{self.username}/status/{tweet_data.get('id', '')}",
                published_at=date,
                collected_at=datetime.now(),
                language="ar",
                metadata={
                    "source_type": SourceType.TWITTER.value,
                    "source_tag": self.source_tag.value,
                    "username": self.username,
                    "tweet_id": tweet_data.get('id'),
                    "retweet_count": metrics.get('retweet_count', 0),
                    "like_count": metrics.get('like_count', 0),
                    "reply_count": metrics.get('reply_count', 0)
                }
            )
            
            return document
            
        except Exception as e:
            logger.error(f"❌ خطأ في تحليل تغريدة Twitter: {e}")
            return None


class TwitterManager:
    """مدير حسابات Twitter متعددة"""
    
    def __init__(self, usernames: List[str], bearer_token: Optional[str] = None):
        """
        تهيئة Twitter Manager
        
        Args:
            usernames: قائمة أسماء المستخدمين
            bearer_token: Twitter API Bearer Token (اختياري)
        """
        self.connectors = [
            TwitterConnector(username, bearer_token=bearer_token)
            for username in usernames
        ]
        logger.info(f"تم تهيئة Twitter Manager مع {len(self.connectors)} حساب")
    
    def fetch_all(self, limit_per_account: Optional[int] = None) -> List[Document]:
        """
        جلب التغريدات من جميع الحسابات
        
        Args:
            limit_per_account: حد لكل حساب
            
        Returns:
            قائمة جميع المستندات
        """
        all_documents = []
        
        for connector in self.connectors:
            try:
                docs = connector.fetch_tweets(limit=limit_per_account)
                all_documents.extend(docs)
            except Exception as e:
                logger.error(f"خطأ في جلب من @{connector.username}: {e}")
        
        logger.info(f"✅ إجمالي التغريدات المجلوبة: {len(all_documents)}")
        return all_documents
