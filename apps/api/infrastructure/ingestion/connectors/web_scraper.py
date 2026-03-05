"""
Web Scraping Connector
موصل لجلب البيانات من صفحات الويب انتقائياً
"""

import logging
import requests
from typing import List, Optional, Dict
from datetime import datetime
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from core.storage.models import Document
from core.ingestion.source_manager import SourceType, SourceTag

logger = logging.getLogger(__name__)


class WebScraper:
    """موصل Web Scraping انتقائي"""
    
    def __init__(
        self,
        base_url: str,
        selectors: Optional[Dict[str, str]] = None,
        source_tag: SourceTag = SourceTag.MEDIA
    ):
        """
        تهيئة Web Scraper
        
        Args:
            base_url: رابط الموقع الأساسي
            selectors: CSS selectors لاستخراج المحتوى
                {
                    "title": "h1.title",
                    "content": "div.article-content",
                    "date": "time.published",
                    "links": "a.article-link"
                }
            source_tag: تصنيف المصدر
        """
        self.base_url = base_url
        self.domain = urlparse(base_url).netloc
        self.source_tag = source_tag
        
        # Selectors افتراضية
        self.selectors = selectors or {
            "title": "h1, .title, article h1, .article-title",
            "content": "article, .content, .article-content, .post-content, main",
            "date": "time, .date, .published, .publish-date",
            "links": "a[href*='/news/'], a[href*='/article/'], a.article-link"
        }
        
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "ar,en-US;q=0.9,en;q=0.8"
        })
        
        logger.info(f"تهيئة Web Scraper: {base_url}")
    
    def fetch_page(self, url: str) -> Optional[BeautifulSoup]:
        """
        جلب صفحة وتحليلها
        
        Args:
            url: رابط الصفحة
            
        Returns:
            BeautifulSoup object أو None
        """
        try:
            response = self.session.get(url, timeout=15, allow_redirects=True)
            response.raise_for_status()
            
            # التحقق من نوع المحتوى
            content_type = response.headers.get('Content-Type', '').lower()
            if 'html' not in content_type:
                logger.warning(f"المحتوى ليس HTML: {content_type}")
                return None
            
            soup = BeautifulSoup(response.content, 'html.parser')
            return soup
            
        except Exception as e:
            logger.error(f"❌ خطأ في جلب الصفحة {url}: {e}")
            return None
    
    def extract_text(self, soup: BeautifulSoup, selector: str) -> Optional[str]:
        """
        استخراج نص من selector
        
        Args:
            soup: BeautifulSoup object
            selector: CSS selector
            
        Returns:
            النص المستخرج أو None
        """
        try:
            # محاولة كل selector في القائمة
            for sel in selector.split(','):
                sel = sel.strip()
                element = soup.select_one(sel)
                if element:
                    text = element.get_text(strip=True)
                    if text:
                        return text
            return None
        except Exception as e:
            logger.debug(f"خطأ في استخراج النص: {e}")
            return None
    
    def extract_links(self, soup: BeautifulSoup, base_url: str) -> List[str]:
        """
        استخراج روابط المقالات
        
        Args:
            soup: BeautifulSoup object
            base_url: رابط الصفحة الأساسية
            
        Returns:
            قائمة الروابط
        """
        links = []
        try:
            for selector in self.selectors["links"].split(','):
                selector = selector.strip()
                elements = soup.select(selector)
                for element in elements:
                    href = element.get('href', '')
                    if href:
                        full_url = urljoin(base_url, href)
                        # التحقق من أن الرابط من نفس الدومين
                        if urlparse(full_url).netloc == self.domain:
                            links.append(full_url)
            
            # إزالة التكرار
            return list(set(links))
        except Exception as e:
            logger.error(f"❌ خطأ في استخراج الروابط: {e}")
            return []
    
    def parse_article(self, url: str, soup: BeautifulSoup) -> Optional[Document]:
        """
        تحليل مقال من صفحة
        
        Args:
            url: رابط المقال
            soup: BeautifulSoup object
            
        Returns:
            Document object أو None
        """
        try:
            # استخراج العنوان
            title = self.extract_text(soup, self.selectors["title"])
            if not title:
                logger.warning(f"لم يتم العثور على عنوان في: {url}")
                return None
            
            # استخراج المحتوى
            content = self.extract_text(soup, self.selectors["content"])
            if not content or len(content) < 50:
                logger.warning(f"المحتوى قصير جداً في: {url}")
                return None
            
            # استخراج التاريخ
            date_str = self.extract_text(soup, self.selectors["date"])
            published_at = self.parse_date(date_str) or datetime.now()
            
            # إنشاء Document
            document = Document(
                title=title,
                content=content,
                source=self.domain,
                source_url=url,
                published_at=published_at,
                collected_at=datetime.now(),
                language="ar",
                metadata={
                    "source_type": SourceType.WEB.value,
                    "source_tag": self.source_tag.value,
                    "domain": self.domain
                }
            )
            
            return document
            
        except Exception as e:
            logger.error(f"❌ خطأ في تحليل المقال {url}: {e}")
            return None
    
    def parse_date(self, date_str: Optional[str]) -> Optional[datetime]:
        """
        تحليل تاريخ من نص
        
        Args:
            date_str: نص التاريخ
            
        Returns:
            datetime object أو None
        """
        if not date_str:
            return None
        
        try:
            # محاولة استخراج من datetime attribute
            # يمكن إضافة مكتبة dateutil لتحليل أفضل
            from dateutil import parser
            return parser.parse(date_str, fuzzy=True)
        except:
            try:
                # محاولة تحليل يدوي
                # يمكن إضافة المزيد من الأنماط
                return datetime.strptime(date_str.strip()[:19], "%Y-%m-%d %H:%M:%S")
            except:
                return None
    
    def scrape_article(self, url: str) -> Optional[Document]:
        """
        جلب وتحليل مقال واحد
        
        Args:
            url: رابط المقال
            
        Returns:
            Document object أو None
        """
        soup = self.fetch_page(url)
        if not soup:
            return None
        
        return self.parse_article(url, soup)
    
    def scrape_list_page(self, url: str, limit: Optional[int] = None) -> List[Document]:
        """
        جلب قائمة مقالات من صفحة
        
        Args:
            url: رابط صفحة القائمة
            limit: حد أقصى لعدد المقالات
            
        Returns:
            قائمة المستندات
        """
        soup = self.fetch_page(url)
        if not soup:
            return []
        
        # استخراج روابط المقالات
        links = self.extract_links(soup, url)
        
        if limit:
            links = links[:limit]
        
        documents = []
        for link in links:
            doc = self.scrape_article(link)
            if doc:
                documents.append(doc)
        
        logger.info(f"✅ تم جلب {len(documents)} مقال من {url}")
        return documents
