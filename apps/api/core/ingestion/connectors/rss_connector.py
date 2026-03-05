"""
RSS Connector
موصل لجلب البيانات من مصادر RSS
"""

import feedparser
import logging
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict, Optional
from datetime import datetime, timedelta
from core.storage.models import Document
import hashlib
import requests
import time
import random

from configs.settings import settings
from configs.rss_countries import get_source_info
from core.ingestion.content_extractor import extract_main_text
from core.ingestion.url_utils import canonicalize_url
from core.ingestion.source_intelligence import get_source_intelligence
from core.ingestion.text_cleaning import domain_from_url, clean_rt, clean_aljazeera, clean_sputnik_arabic, trim_before_title


logger = logging.getLogger(__name__)

# RT Arabic sometimes uses UUID subdomains (e.g. www.<uuid>.rtarabic.com) whose SSL cert
# does not match the hostname, causing CERTIFICATE_VERIFY_FAILED. Skip full-page fetch for these.
_RTARABIC_UUID_SUBDOMAIN_RE = re.compile(
    r"^(?:www\.|m\.)?[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\.rtarabic\.com$"
)


def _is_rtarabic_uuid_subdomain(url: str) -> bool:
    """Return True if url's host is an RT Arabic UUID subdomain (SSL mismatch)."""
    try:
        from urllib.parse import urlparse
        host = (urlparse(url).netloc or "").lower()
        return bool(host and _RTARABIC_UUID_SUBDOMAIN_RE.match(host))
    except Exception:
        return False


def _extract_embedded_feed_from_html(raw: bytes) -> Optional[feedparser.FeedParserDict]:
    """
    عند استلام HTML، محاولة استخراج بلوك RSS/Atom مضمّن وتحليله.
    بعض المواقع تُرجع صفحة HTML تحتوي على <rss> أو <feed> داخلها.
    """
    if not raw or len(raw) > 5_000_000:
        return None
    try:
        text = raw.decode("utf-8", errors="replace")
    except Exception:
        return None
    # استخراج أول بلوك <rss>...</rss> أو <feed>...</feed>
    for tag in ("rss", "feed"):
        start_m = re.search(rf"<{tag}[^>]*>", text, re.IGNORECASE | re.DOTALL)
        if not start_m:
            continue
        start = start_m.start()
        # إغلاق يطابق نفس الوسم (RSS عادة بدون namespace؛ Atom قد يكون feed)
        end_m = re.search(rf"</{tag}\s*>", text[start:], re.IGNORECASE)
        if not end_m:
            continue
        end = start + end_m.end()
        chunk = text[start:end]
        if len(chunk) < 200:
            continue
        feed = feedparser.parse(chunk)
        if getattr(feed, "entries", None):
            return feed
    return None


def _looks_like_binary_text(text: str) -> bool:
    """
    كشف سريع للنص "غير النصي" (غالباً bytes مضغوطة تم فكّها بشكل خاطئ).
    نستخدمه لتجنب تخزين محتوى RSS معطوب مثل SkyNews.
    """
    if not text:
        return False
    n = len(text)
    # control chars (باستثناء \n\r\t) + replacement char
    bad = 0
    for ch in text:
        o = ord(ch)
        if o == 0xFFFD:
            bad += 1
        elif o < 32 and ch not in ("\n", "\r", "\t"):
            bad += 1
    # إذا كانت نسبة "bad" عالية أو العدد كبير جداً → محتوى معطوب
    return bad >= 500 or (bad / max(1, n)) >= 0.02


class RSSConnector:
    """موصل RSS لجلب الأخبار"""
    
    def __init__(self, feed_url: str, use_source_intelligence: bool = True):
        """
        تهيئة موصل RSS
        
        Args:
            feed_url: رابط RSS Feed
            use_source_intelligence: استخدام Source Intelligence Layer (سيناريو 3)
        """
        self.feed_url = feed_url
        self.session = requests.Session()  # Session واحدة لجميع الطلبات
        self.source_intelligence = get_source_intelligence() if use_source_intelligence else None
        logger.info(f"تهيئة RSS Connector: {feed_url}")
    
    def fetch_feed(self) -> Optional[feedparser.FeedParserDict]:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
            "Accept": "application/rss+xml, application/atom+xml, application/xml;q=0.9, */*;q=0.8",
            "Accept-Encoding": "gzip, deflate",
        }
        max_tries = 2
        for attempt in range(1, max_tries + 1):
            try:
                logger.info(f"جارٍ جلب RSS Feed: {self.feed_url}")
                r = self.session.get(
                    self.feed_url, headers=headers, timeout=25, allow_redirects=True
                )
                ctype = (r.headers.get("Content-Type") or "").lower()
                feed = feedparser.parse(r.content)

                if "html" in ctype and "xml" not in ctype:
                    if getattr(feed, "entries", None):
                        logger.warning(
                            f"RSS feed returned HTML content-type but parsed entries; continuing | url={self.feed_url} | content-type={ctype}"
                        )
                    else:
                        # محاولة استخراج feed مضمّن من صفحة HTML قبل التخلي
                        embedded = _extract_embedded_feed_from_html(r.content)
                        if embedded and getattr(embedded, "entries", None):
                            logger.warning(
                                f"RSS feed returned HTML; used embedded feed | url={self.feed_url} | entries={len(embedded.entries)}"
                            )
                            return embedded
                        logger.warning(f"RSS feed returned HTML not XML | url={self.feed_url} | content-type={ctype}")
                        return None

                if getattr(feed, "bozo", False):
                    logger.warning(f"تحذير في تحليل RSS: {getattr(feed, 'bozo_exception', '')}")

                return feed
            except (requests.exceptions.SSLError, requests.exceptions.ConnectionError) as e:
                if attempt < max_tries:
                    logger.debug(f"إعادة محاولة جلب RSS بعد خطأ اتصال/SSL (محاولة {attempt}/{max_tries}): {e}")
                    time.sleep(1.5 * attempt)
                else:
                    logger.error(f"❌ خطأ في جلب RSS Feed (بعد {max_tries} محاولات): {e}")
                    return None
            except requests.exceptions.RequestException as e:
                logger.error(f"❌ خطأ في جلب RSS Feed: {e}")
                return None
            except Exception as e:
                logger.error(f"❌ خطأ في جلب RSS Feed: {e}")
                return None
        return None
    
    def get_source_name(self, feed: Optional[feedparser.FeedParserDict] = None) -> str:
        """
        استخراج اسم المصدر من Feed
        
        Args:
            feed: FeedParserDict (اختياري)
            
        Returns:
            اسم المصدر
        """
        # محاولة استخراج من feed
        if feed:
            # من feed.title
            if hasattr(feed, 'feed') and hasattr(feed.feed, 'title') and feed.feed.title:
                return feed.feed.title.strip()
            # من feed.link
            if hasattr(feed, 'feed') and hasattr(feed.feed, 'link') and feed.feed.link:
                from urllib.parse import urlparse
                domain = urlparse(feed.feed.link).netloc
                if domain:
                    return domain.replace('www.', '')
        
        # استخراج من feed_url
        from urllib.parse import urlparse
        parsed = urlparse(self.feed_url)
        domain = parsed.netloc.replace('www.', '')
        
        # تحسين اسم المصدر
        if 'bbc' in domain.lower():
            return 'BBC Arabic'
        elif 'aljazeera' in domain.lower():
            return 'Al Jazeera'
        elif 'cnn' in domain.lower():
            return 'CNN Arabic'
        elif 'rt' in domain.lower():
            return 'RT Arabic'
        elif 'skynewsarabia' in domain.lower():
            return 'سكاي نيوز عربية'
        elif 'sabq' in domain.lower():
            return 'سبق'
        elif 'alghad' in domain.lower():
            return 'الغد'
        elif 'alquds' in domain.lower():
            return 'القدس العربي'
        elif 'al-sabeel' in domain.lower() or 'sabeel' in domain.lower():
            return 'السبيل'
        elif 'arab48' in domain.lower() or '48arab' in domain.lower():
            return 'عرب 48'
        elif domain:
            return domain
        else:
            return 'RSS'
    
    def fetch_article_html(self, url: str) -> Optional[str]:
        """
        جلب HTML من صفحة الخبر
        
        Args:
            url: رابط صفحة الخبر
            
        Returns:
            محتوى HTML أو None
        """
        # Skip RT Arabic UUID subdomains (SSL hostname mismatch)
        if _is_rtarabic_uuid_subdomain(url):
            logger.debug("⏭️  تخطي جلب HTML لرابط RT Arabic بـ subdomain UUID (SSL mismatch) | url=%s", url[:80])
            return None
        # Generate simple URL variants (mobile/amp/feed) to bypass site-specific blocks
        def _generate_url_variants(u: str):
            variants = [u]
            try:
                parsed = requests.utils.urlparse(u)
                host = parsed.netloc
                path = parsed.path or ''
                # AMP variant (many sites serve /amp)
                if not path.endswith('/amp'):
                    variants.append(parsed.scheme + '://' + host + path.rstrip('/') + '/amp')
                # mobile subdomain
                if host.startswith('www.'):
                    mhost = host.replace('www.', 'm.')
                    variants.append(parsed.scheme + '://' + mhost + path)
                # mobile view query
                variants.append(u + ('&' if '?' in u else '?') + 'view=mobile')
            except Exception:
                pass
            # unique preserve order
            seen = set()
            out = []
            for v in variants:
                if v not in seen:
                    seen.add(v)
                    out.append(v)
            return out

        variants = _generate_url_variants(url)

        # Rotating User-Agent pool (small set, extendable)
        USER_AGENTS = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/15.1 Safari/605.1.15",
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/109.0.0.0 Safari/537.36",
            "Mozilla/5.0 (iPhone; CPU iPhone OS 15_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/15.0 Mobile/15E148 Safari/604.1",
        ]

        max_attempts = getattr(settings, "RSS_FETCH_MAX_ATTEMPTS", 3)
        backoff_base = getattr(settings, "RSS_FETCH_BACKOFF_BASE", 1)

        attempt = 0
        last_exception = None
        while attempt < max_attempts:
            attempt += 1
            ua = random.choice(USER_AGENTS)
            # choose a variant to try (rotate variants across attempts)
            candidate_url = variants[(attempt - 1) % len(variants)]
            headers = {
                "User-Agent": ua,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "ar,en-US;q=0.9,en;q=0.8",
                "Accept-Encoding": "gzip, deflate",
                "Connection": "keep-alive",
                "Referer": candidate_url.split("//")[0] + "//" + candidate_url.split("//")[1].split('/')[0],
            }

            # Add extra headers on retries to mimic real browsers
            if attempt > 1:
                headers.update({
                    "Sec-Fetch-Site": "same-origin",
                    "Sec-Fetch-Mode": "navigate",
                    "Sec-Fetch-Dest": "document",
                    "Upgrade-Insecure-Requests": "1",
                    "Sec-CH-UA": '"Chromium";v="120", "Google Chrome";v="120"',
                    "Sec-CH-UA-Mobile": "?0",
                })

            try:
                logger.debug(f"Attempt {attempt}/{max_attempts} fetching candidate: {candidate_url} | UA={ua}")
                r = self.session.get(
                    candidate_url,
                    headers=headers,
                    timeout=getattr(settings, "RSS_FETCH_TIMEOUT_SECONDS", 20),
                    allow_redirects=True,
                )

                # Log and handle 403 explicitly
                if r.status_code == 403:
                    logger.warning(f"⚠️  403 Forbidden fetching article (attempt {attempt}/{max_attempts}) | candidate={candidate_url[:80]} | UA={ua}")
                    # Log response headers to help debugging
                    try:
                        hdrs = dict(r.headers)
                        logger.debug(f"403 response headers: {hdrs}")
                    except Exception:
                        pass
                    last_exception = requests.exceptions.HTTPError(f"403 for {url}")
                    # retry after backoff if attempts remain
                    if attempt < max_attempts:
                        time.sleep(backoff_base * (2 ** (attempt - 1)))
                        continue
                    else:
                        return None

                # Raise for other HTTP errors
                r.raise_for_status()

                content_type = (r.headers.get("Content-Type") or "").lower()
                if not any(ct in content_type for ct in ["text/html", "application/xhtml+xml", "text/xml"]):
                    logger.debug(f"⚠️  Content-Type غير HTML: {content_type} | url={url[:80]}")
                    return None

                max_bytes = getattr(settings, "RSS_MAX_HTML_BYTES", 2_000_000)
                content = r.content[:max_bytes]

                enc = r.encoding or "utf-8"
                try:
                    return content.decode(enc, errors="replace")
                except Exception:
                    return content.decode("utf-8", errors="replace")

            except requests.exceptions.RequestException as e:
                logger.warning(f"⚠️  فشل جلب صفحة الخبر (attempt {attempt}/{max_attempts}): {e} | url={url[:80]}")
                last_exception = e
                if attempt < max_attempts:
                    time.sleep(backoff_base * (2 ** (attempt - 1)))
                    continue
                else:
                    return None

        # If we exit loop without a return, log last exception
        if last_exception:
            logger.warning(f"⚠️  فشل جلب صفحة الخبر بعد {max_attempts} محاولات: {last_exception} | url={url[:80]}")
        # If Playwright fallback is enabled for this domain, try it now
        try:
            from requests.utils import urlparse as _urlparse
            dom = _urlparse(url).netloc or ""
            if getattr(settings, "RSS_ALLOW_PLAYWRIGHT", False):
                allowed = getattr(settings, "RSS_PLAYWRIGHT_DOMAINS", []) or []
                # substring match on domain
                if any(d in dom for d in allowed):
                    try:
                        from core.ingestion.connectors.playwright_fetcher import fetch_article_with_playwright
                        logger.info(f"🧭 محاولة Playwright كحل بديل للمجال الحساس | domain={dom} | url={url[:80]}")
                        html = fetch_article_with_playwright(url, timeout=getattr(settings, "RSS_FETCH_TIMEOUT_SECONDS", 20))
                        if html:
                            logger.info(f"✅ Playwright نجح في جلب HTML للمقال | url={url[:80]}")
                            return html
                        else:
                            logger.warning(f"⚠️  Playwright لم ينجح في جلب محتوى HTML | url={url[:80]}")
                    except Exception as e:
                        logger.warning(f"⚠️  خطأ أثناء محاولة Playwright: {e}")
        except Exception:
            pass

        return None
    
    def parse_entry(self, entry: Dict, feed: Optional[feedparser.FeedParserDict] = None) -> Optional[Document]:
        """
        تحويل إدخال RSS إلى Document
        
        Args:
            entry: إدخال RSS
            feed: FeedParserDict (للاستخراج اسم المصدر)
            
        Returns:
            Document أو None
        """
        try:
            # استخراج البيانات
            title = entry.get('title', '').strip()
            link_raw = entry.get('link', '')
            # تطبيع URL (إزالة UTM parameters)
            link = canonicalize_url(link_raw) if link_raw else ''
            
            # المحتوى (يفضل content ثم summary)
            content = ''
            if 'content' in entry:
                content = entry.content[0].value if isinstance(entry.content, list) else entry.content
            elif 'summary' in entry:
                content = entry.summary
            elif 'description' in entry:
                content = entry.description

            # قد تكون بعض القيم bytes (أو نص معطوب) - حاول تحويلها إلى str بأمان
            if isinstance(content, (bytes, bytearray)):
                try:
                    content = content.decode("utf-8", errors="replace")
                except Exception:
                    content = str(content)
            
            # تنظيف HTML من المحتوى (كتم تحذير "looks like filename" لبعض مقتطفات RSS)
            import warnings
            from bs4 import BeautifulSoup
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                soup = BeautifulSoup(content, 'html.parser')
            content = soup.get_text().strip()

            # إذا كان المحتوى يبدو "binary"/مضغوطاً، لا نخزنه كنص
            if _looks_like_binary_text(content):
                logger.warning(f"⚠️  RSS content يبدو معطوباً/مضغوطاً - سيتم تجاهله لصالح HTML fetch | url={link[:80]}")
                content = ""

            # تنظيف boilerplate بناءً على الدومين (حتى لو كان RSS طويل)
            dom = domain_from_url(link) if link else ""
            if dom and ("rtarabic" in dom or "rt.com" in dom):
                content = clean_rt(content, title=title)
            elif dom and "aljazeera" in dom:
                content = clean_aljazeera(content, title=title)
            elif dom and ("sarabic.ae" in dom or "sputniknews" in dom):
                content = clean_sputnik_arabic(content, title=title)
            
            # Source Intelligence: Sampling (سيناريو 3)
            # ملاحظة: link تم canonicalize بالفعل
            if self.source_intelligence:
                if not self.source_intelligence.should_sample_article(link):
                    logger.debug(f"⏭️  تخطي مقال (Sampling) | url={link[:80]}")
                    return None  # تخطي هذا المقال
            
            # إذا كان محتوى RSS مقتطفاً فقط، حاول جلب النص الكامل من صفحة الخبر
            extraction_method = "rss"
            should_fetch = False
            
            if getattr(settings, "RSS_FETCH_ARTICLE_CONTENT", True) and link:
                min_len = getattr(settings, "RSS_MIN_RSS_TEXT_LEN", 250)
                
                # Source Intelligence: قرار جلب HTML (سيناريو 3)
                # ملاحظة: link تم canonicalize بالفعل، التصنيف بناءً على domain المقال
                if self.source_intelligence:
                    should_fetch = self.source_intelligence.should_fetch_html(
                        link,  # article_url (بعد canonicalization)
                        len(content),
                        min_len
                    )
                else:
                    # السلوك القديم: فقط إذا كان RSS قصير
                    should_fetch = len(content) < min_len

                # إذا كان RSS فارغاً أو يبدو معطوباً، أجبر جلب HTML
                if not content:
                    should_fetch = True

                # قواعد خاصة: سكاي نيوز/RT/الجزيرة — نفضّل النص الكامل من الصفحة
                dom = domain_from_url(link)
                if dom and ("skynewsarabia.com" in dom or "rtarabic" in dom or "rt.com" in dom or "aljazeera" in dom or "sarabic.ae" in dom or "sputniknews" in dom):
                    should_fetch = True
                # RT Arabic UUID subdomains have SSL hostname mismatch — use RSS only
                if should_fetch and _is_rtarabic_uuid_subdomain(link):
                    should_fetch = False

                # Site-specific fallback: some sites block direct HTML fetches (403).
                # For these, prefer using RSS content to avoid repeated 403s.
                if dom and ("france24" in dom or "bloomberg" in dom):
                    should_fetch = False
                
                # Site-specific enhancement: Reuters — attempt HTML fetch when RSS is short
                if dom and "reuters" in dom:
                    should_fetch = True
                
                if should_fetch:
                    html = self.fetch_article_html(link)
                    if html:
                        extracted, method = extract_main_text(html, url=link)
                        # إذا احتوى النص المستخرج على العنوان، قص أي نص قبله (يزيل عناصر التنقل/Stories/Share...)
                        if extracted and title:
                            try:
                                t_norm = " ".join(title.split())
                                # حاول التطابق بجزء من العنوان لتجاوز اختلافات الاقتباس
                                probe = t_norm[:60]
                                idx = extracted.find(probe)
                                if idx > 0:
                                    extracted = extracted[idx:]
                            except Exception:
                                pass
                        # لا تقبل نصاً مستخرجاً يبدو مضغوطاً/غير نصي
                        if extracted and _looks_like_binary_text(extracted):
                            extracted = ""

                        # تنظيف boilerplate بعد الاستخراج
                        dom2 = domain_from_url(link)
                        if extracted and dom2:
                            if "rtarabic" in dom2 or "rt.com" in dom2:
                                extracted = clean_rt(extracted, title=title)
                            elif "aljazeera" in dom2:
                                extracted = clean_aljazeera(extracted, title=title)
                            elif "sarabic.ae" in dom2 or "sputniknews" in dom2:
                                extracted = clean_sputnik_arabic(extracted, title=title)
                            else:
                                extracted = trim_before_title(extracted, title)
                        # تحسين شرط الجودة: حد أدنى ثابت + نسبة تحسن
                        min_extracted = 600  # حد أدنى للنص المستخرج
                        min_improvement = max(len(content) + 120, int(len(content) * 1.3))  # نسبة تحسن
                        if extracted and len(extracted) >= min_extracted and len(extracted) > min_improvement:
                            content = extracted
                            extraction_method = method
                            logger.debug(f"✅ تم جلب النص الكامل من صفحة الخبر (method={method}, {len(extracted)} chars) | url={link[:80]}")
                        else:
                            logger.debug(f"⚠️  النص المستخرج غير كافٍ (extracted={len(extracted) if extracted else 0}, required={min_extracted}) | url={link[:80]}")
            
            # التاريخ
            published_at = datetime.now()
            if 'published_parsed' in entry and entry.published_parsed:
                published_at = datetime(*entry.published_parsed[:6])
            elif 'updated_parsed' in entry and entry.updated_parsed:
                published_at = datetime(*entry.updated_parsed[:6])
            
            # إنشاء معرف فريد من الرابط
            doc_id = hashlib.md5(link.encode()).hexdigest()
            
            # استخراج اسم المصدر
            source_name = self.get_source_name(feed)
            # لغة المستند من مصدر RSS (مثلاً JPost = en، BBC Arabic = ar)
            source_info = get_source_info(self.feed_url)
            doc_language = (source_info.get("language") or "ar").strip().lower()
            if doc_language not in ("ar", "en", "fr", "es", "tr"):
                doc_language = "ar"

            # إنشاء Document
            document = Document(
                id=doc_id,
                title=title,
                content=content,
                source=source_name,
                source_url=link,
                published_at=published_at,
                collected_at=datetime.now(),
                language=doc_language,
                metadata={
                    "feed_url": self.feed_url,
                    "author": entry.get('author', ''),
                    "tags": [tag.term for tag in entry.get('tags', [])],
                    "extraction_method": extraction_method
                }
            )
            
            return document
            
        except Exception as e:
            logger.error(f"❌ خطأ في تحليل إدخال RSS: {e}")
            return None
    
    def fetch_documents(self, limit: Optional[int] = None, hours_back: int = 12) -> List[Document]:
        """
        جلب المستندات من RSS Feed (من آخر hours_back ساعة).
        يستخدم UTC للمقارنة لأن feedparser يُرجع التواريخ بـ UTC.
        
        Args:
            limit: حد أقصى لعدد المستندات (None = جميع)
            hours_back: عدد الساعات للرجوع (افتراضي: 12 ساعة)
            
        Returns:
            قائمة المستندات
        """
        feed = self.fetch_feed()
        if not feed:
            return []
        
        # استخدام UTC لاتساق المقارنة (تواريخ الـ feed عادةً UTC)
        now_utc = datetime.utcnow()
        cutoff_time = now_utc - timedelta(hours=hours_back)
        
        documents = []
        entries = feed.entries[:limit] if limit else feed.entries
        skipped_old = 0
        
        for entry in entries:
            # استخراج تاريخ النشر (feedparser يُرجع published_parsed بـ UTC)
            published_at = now_utc  # افتراضي: ندخل الخبر إذا لم يكن له تاريخ
            if getattr(entry, 'published_parsed', None):
                try:
                    published_at = datetime(*entry.published_parsed[:6])
                except (TypeError, IndexError):
                    pass
            elif getattr(entry, 'updated_parsed', None):
                try:
                    published_at = datetime(*entry.updated_parsed[:6])
                except (TypeError, IndexError):
                    pass
            
            # فلترة: فقط الأخبار ضمن النافذة الزمنية
            if published_at < cutoff_time:
                skipped_old += 1
                continue
            
            doc = self.parse_entry(entry, feed)
            if doc:
                documents.append(doc)
        
        if skipped_old:
            logger.debug(f"تخطي {skipped_old} إدخال أقدم من {hours_back}h | feed={self.feed_url[:60]}")
        logger.info(f"✅ تم جلب {len(documents)} مستند من RSS Feed (من آخر {hours_back} ساعة)")
        return documents


class RSSManager:
    """مدير RSS متعدد المصادر"""
    
    def __init__(self, feed_urls: List[str], use_source_intelligence: bool = True):
        """
        تهيئة RSS Manager
        
        Args:
            feed_urls: قائمة روابط RSS
            use_source_intelligence: استخدام Source Intelligence Layer (سيناريو 3)
        """
        self.feed_urls = feed_urls
        self.use_source_intelligence = use_source_intelligence
        self.connectors = [RSSConnector(url, use_source_intelligence=self.use_source_intelligence) for url in feed_urls]
        logger.info(f"تم تهيئة RSS Manager مع {len(self.connectors)} مصدر (Source Intelligence: {use_source_intelligence})")
    
    def fetch_all(self, limit_per_feed: Optional[int] = None, hours_back: int = 48) -> List[Document]:
        """
        جلب المستندات من جميع المصادر (من آخر 48 ساعة فقط)
        
        Args:
            limit_per_feed: حد لكل مصدر
            hours_back: عدد الساعات للرجوع (افتراضي: 48 ساعة)
            
        Returns:
            قائمة جميع المستندات
        """
        all_documents = []
        max_workers = max(1, int(getattr(settings, "RSS_FEED_FETCH_MAX_WORKERS", 8)))

        if len(self.connectors) <= 1 or max_workers == 1:
            for connector in self.connectors:
                try:
                    docs = connector.fetch_documents(limit=limit_per_feed, hours_back=hours_back)
                    all_documents.extend(docs)
                except Exception as e:
                    logger.error(f"خطأ في جلب من {connector.feed_url}: {e}")
        else:
            workers = min(max_workers, len(self.connectors))
            logger.info(f"🚀 بدء جلب RSS بالتوازي | workers={workers} | feeds={len(self.connectors)}")
            with ThreadPoolExecutor(max_workers=workers) as executor:
                future_to_connector = {
                    executor.submit(connector.fetch_documents, limit=limit_per_feed, hours_back=hours_back): connector
                    for connector in self.connectors
                }
                for future in as_completed(future_to_connector):
                    connector = future_to_connector[future]
                    try:
                        docs = future.result()
                        all_documents.extend(docs)
                    except Exception as e:
                        logger.error(f"خطأ في جلب من {connector.feed_url}: {e}")
        
        logger.info(f"✅ إجمالي المستندات المجلوبة: {len(all_documents)} (من آخر {hours_back} ساعة)")
        return all_documents

