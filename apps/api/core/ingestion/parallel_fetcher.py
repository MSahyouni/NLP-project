"""
Parallel Fetcher
جلب متوازي للصفحات مع semaphore و backoff

سيناريو 2: حجم كبير (10-30k خبر/يوم)
"""

import asyncio
import logging
from typing import List, Optional, Dict, Tuple
from urllib.parse import urlparse
import aiohttp
from aiohttp import ClientSession, TCPConnector
from core.ingestion.url_utils import extract_domain

logger = logging.getLogger(__name__)


class ParallelFetcher:
    """
    جلب متوازي للصفحات مع:
    - Semaphore لكل domain (5-10 requests)
    - Global semaphore (حد أقصى إجمالي)
    - Exponential backoff للـ 429/503
    - Content-Type check
    """
    
    def __init__(
        self,
        max_concurrent: int = 10,
        per_domain: int = 5,
        timeout: int = 20,
        max_retries: int = 3,
        backoff_base: float = 2.0
    ):
        """
        تهيئة Parallel Fetcher
        
        Args:
            max_concurrent: الحد الأقصى للطلبات المتزامنة (إجمالي)
            per_domain: الحد الأقصى للطلبات المتزامنة لكل domain
            timeout: timeout لكل طلب (ثواني)
            max_retries: عدد المحاولات عند الفشل
            backoff_base: قاعدة exponential backoff
        """
        self.max_concurrent = max_concurrent
        self.per_domain = per_domain
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff_base = backoff_base
        
        # Global semaphore
        self.global_semaphore = asyncio.Semaphore(max_concurrent)
        
        # Domain-specific semaphores
        self.domain_semaphores: Dict[str, asyncio.Semaphore] = {}
        
        # Session (سيتم إنشاؤه في async context)
        self.session: Optional[ClientSession] = None
    
    async def __aenter__(self):
        """Async context manager entry"""
        # TCPConnector مع limits صحيحة (DNS/Connector limits)
        connector = TCPConnector(
            limit=self.max_concurrent,  # Total connection pool
            limit_per_host=self.per_domain,  # Per-domain limit
            ttl_dns_cache=300,  # DNS cache TTL
            force_close=False  # Reuse connections
        )
        # Timeout محسّن (connect, sock_read)
        timeout = aiohttp.ClientTimeout(
            total=self.timeout,
            connect=5,  # Connection timeout
            sock_read=15  # Socket read timeout
        )
        self.session = ClientSession(
            connector=connector,
            timeout=timeout,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "ar,en-US;q=0.9,en;q=0.8",
                "Accept-Encoding": "gzip, deflate, br",
            }
        )
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        if self.session:
            await self.session.close()
    
    def _get_domain_semaphore(self, domain: str) -> asyncio.Semaphore:
        """الحصول على semaphore لـ domain معين"""
        if domain not in self.domain_semaphores:
            self.domain_semaphores[domain] = asyncio.Semaphore(self.per_domain)
        return self.domain_semaphores[domain]
    
    async def fetch_with_backoff(
        self,
        url: str,
        max_bytes: int = 2_000_000
    ) -> Tuple[Optional[str], Optional[str], Optional[Dict]]:
        """
        جلب صفحة مع backoff تلقائي و Retry-After support
        
        Returns:
            (html_content, error_message, metadata) - error_message يكون None عند النجاح
            metadata: {status_code, content_type, final_url, bytes, elapsed_ms}
        """
        if not self.session:
            raise RuntimeError("ParallelFetcher must be used as async context manager")
        
        domain = extract_domain(url) or "unknown"
        domain_semaphore = self._get_domain_semaphore(domain)
        
        async with self.global_semaphore:
            async with domain_semaphore:
                for attempt in range(self.max_retries):
                    try:
                        import time
                        start_time = time.time()
                        
                        async with self.session.get(url, allow_redirects=True) as response:
                            elapsed_ms = int((time.time() - start_time) * 1000)
                            
                            # Check status code
                            if response.status == 429 or response.status == 503:
                                # قراءة Retry-After إن وُجد
                                retry_after = response.headers.get("Retry-After")
                                if retry_after:
                                    try:
                                        wait_time = int(retry_after)
                                    except ValueError:
                                        wait_time = self.backoff_base ** attempt
                                else:
                                    wait_time = self.backoff_base ** attempt
                                
                                logger.debug(
                                    f"⚠️  Rate limit ({response.status}) على {domain}, "
                                    f"انتظار {wait_time:.1f}s (Retry-After: {retry_after or 'N/A'})"
                                )
                                await asyncio.sleep(wait_time)
                                continue
                            
                            response.raise_for_status()
                            
                            # Check Content-Type
                            content_type = (response.headers.get("Content-Type") or "").lower()
                            if not any(ct in content_type for ct in ["text/html", "application/xhtml+xml", "text/xml"]):
                                logger.debug(f"⚠️  Content-Type غير HTML: {content_type} | url={url[:80]}")
                                metadata = {
                                    "status_code": response.status,
                                    "content_type": content_type,
                                    "final_url": str(response.url),
                                    "bytes": 0,
                                    "elapsed_ms": elapsed_ms
                                }
                                return None, f"Invalid Content-Type: {content_type}", metadata
                            
                            # Read content (with max_bytes limit)
                            content_bytes = await response.read()
                            content_size = len(content_bytes)
                            if content_size > max_bytes:
                                content_bytes = content_bytes[:max_bytes]
                                logger.debug(f"⚠️  تم قطع المحتوى إلى {max_bytes} bytes | url={url[:80]}")
                            
                            # Decode
                            enc = response.charset or "utf-8"
                            try:
                                html = content_bytes.decode(enc, errors="replace")
                            except Exception:
                                html = content_bytes.decode("utf-8", errors="replace")
                            
                            # Metadata للنتيجة
                            metadata = {
                                "status_code": response.status,
                                "content_type": content_type,
                                "final_url": str(response.url),
                                "bytes": content_size,
                                "elapsed_ms": elapsed_ms
                            }
                            
                            return html, None, metadata
                            
                    except asyncio.TimeoutError:
                        if attempt == self.max_retries - 1:
                            error_msg = f"Timeout بعد {self.max_retries} محاولات"
                            logger.warning(f"⚠️  {error_msg} | url={url[:80]}")
                            return None, error_msg, {"status_code": None, "error": "timeout"}
                        await asyncio.sleep(self.backoff_base ** attempt)
                        
                    except aiohttp.ClientError as e:
                        if attempt == self.max_retries - 1:
                            error_msg = f"Client error: {str(e)}"
                            logger.warning(f"⚠️  {error_msg} | url={url[:80]}")
                            return None, error_msg, {"status_code": None, "error": str(e)}
                        await asyncio.sleep(self.backoff_base ** attempt)
                        
                    except Exception as e:
                        error_msg = f"Unexpected error: {str(e)}"
                        logger.warning(f"⚠️  {error_msg} | url={url[:80]}")
                        return None, error_msg, {"status_code": None, "error": str(e)}
        
        return None, "فشل بعد جميع المحاولات", {"status_code": None, "error": "max_retries_exceeded"}
    
    async def fetch_batch(
        self,
        urls: List[str],
        max_bytes: int = 2_000_000
    ) -> Dict[str, Tuple[Optional[str], Optional[str], Optional[Dict]]]:
        """
        جلب دفعة من URLs
        
        Returns:
            Dict[url, (html_content, error_message, metadata)]
            metadata: {status_code, content_type, final_url, bytes, elapsed_ms}
        """
        tasks = [self.fetch_with_backoff(url, max_bytes) for url in urls]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        output = {}
        for url, result in zip(urls, results):
            if isinstance(result, Exception):
                output[url] = (None, str(result), {"error": str(result)})
            else:
                output[url] = result
        
        return output


async def fetch_articles_parallel(
    urls: List[str],
    max_concurrent: int = 10,
    per_domain: int = 5,
    timeout: int = 20,
    max_bytes: int = 2_000_000
) -> Dict[str, Tuple[Optional[str], Optional[str], Optional[Dict]]]:
    """
    دالة مساعدة لجلب دفعة من URLs بشكل متوازي
    
    Args:
        urls: قائمة URLs
        max_concurrent: الحد الأقصى للطلبات المتزامنة (إجمالي)
        per_domain: الحد الأقصى للطلبات المتزامنة لكل domain
        timeout: timeout لكل طلب
        max_bytes: الحد الأقصى لحجم المحتوى
        
    Returns:
        Dict[url, (html_content, error_message, metadata)]
        metadata: {status_code, content_type, final_url, bytes, elapsed_ms}
    """
    async with ParallelFetcher(
        max_concurrent=max_concurrent,
        per_domain=per_domain,
        timeout=timeout
    ) as fetcher:
        return await fetcher.fetch_batch(urls, max_bytes)
