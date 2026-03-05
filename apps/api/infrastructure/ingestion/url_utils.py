"""
URL Utilities
أدوات معالجة URLs
"""

import re
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse
from typing import Optional


def canonicalize_url(url: str) -> str:
    """
    توحيد URL (Canonicalization)
    
    - إزالة UTM parameters
    - ترتيب query parameters
    - إزالة fragments
    - توحيد scheme و host
    
    Args:
        url: URL الأصلي
        
    Returns:
        URL موحد
    """
    if not url:
        return ""
    
    try:
        # Parse URL
        parsed = urlparse(url)
        
        # توحيد scheme (http -> https إذا أمكن)
        scheme = parsed.scheme.lower() if parsed.scheme else 'http'
        if scheme not in ['http', 'https']:
            scheme = 'http'
        
        # توحيد host (lowercase)
        netloc = parsed.netloc.lower() if parsed.netloc else ''
        
        # إزالة fragments
        fragment = ''
        
        # معالجة query parameters
        query_params = parse_qs(parsed.query, keep_blank_values=False)
        
        # إزالة UTM parameters
        utm_params = [
            'utm_source', 'utm_medium', 'utm_campaign', 'utm_term', 'utm_content',
            'utm_id', 'utm_source_platform', 'utm_creative_format',
            'fbclid', 'gclid', 'ref', 'source', 'medium'
        ]
        
        cleaned_params = {}
        for key, values in query_params.items():
            key_lower = key.lower()
            # إزالة UTM parameters
            if key_lower not in utm_params:
                # إزالة parameters فارغة
                if values and values[0]:
                    cleaned_params[key] = values[0] if len(values) == 1 else values
        
        # ترتيب query parameters
        sorted_params = sorted(cleaned_params.items())
        query = urlencode(sorted_params, doseq=True) if sorted_params else ''
        
        # إعادة بناء URL
        canonical = urlunparse((
            scheme,
            netloc,
            parsed.path or '/',
            parsed.params,
            query,
            fragment
        ))
        
        return canonical
        
    except Exception as e:
        # في حالة الخطأ، إرجاع URL الأصلي
        return url


def normalize_url(url: str) -> str:
    """
    تطبيع URL (Normalization)
    
    - إزالة trailing slashes (في بعض الحالات)
    - توحيد encoding
    
    Args:
        url: URL الأصلي
        
    Returns:
        URL مطبيع
    """
    if not url:
        return ""
    
    # تطبيق canonicalization أولاً
    normalized = canonicalize_url(url)
    
    # إزالة trailing slash من path (إلا إذا كان root)
    if normalized.endswith('/') and len(urlparse(normalized).path) > 1:
        normalized = normalized.rstrip('/')
    
    return normalized


def extract_domain(url: str) -> Optional[str]:
    """
    استخراج domain من URL
    
    Args:
        url: URL
        
    Returns:
        Domain أو None
    """
    try:
        parsed = urlparse(url)
        return parsed.netloc.lower() if parsed.netloc else None
    except Exception:
        return None


def is_same_domain(url1: str, url2: str) -> bool:
    """
    التحقق من أن URL1 و URL2 من نفس domain
    
    Args:
        url1: URL الأول
        url2: URL الثاني
        
    Returns:
        True إذا كانا من نفس domain
    """
    domain1 = extract_domain(url1)
    domain2 = extract_domain(url2)
    
    if not domain1 or not domain2:
        return False
    
    return domain1 == domain2


def remove_utm_params(url: str) -> str:
    """
    إزالة UTM parameters من URL
    
    Args:
        url: URL الأصلي
        
    Returns:
        URL بدون UTM parameters
    """
    return canonicalize_url(url)


def get_url_fingerprint(url: str) -> str:
    """
    الحصول على fingerprint للـ URL (للكشف عن التكرار)
    
    Args:
        url: URL
        
    Returns:
        Fingerprint string
    """
    canonical = canonicalize_url(url)
    
    # إزالة scheme للحصول على fingerprint أكثر مرونة
    parsed = urlparse(canonical)
    fingerprint = f"{parsed.netloc}{parsed.path}"
    
    if parsed.query:
        # ترتيب query parameters
        params = parse_qs(parsed.query)
        sorted_params = sorted(params.items())
        query_str = urlencode(sorted_params, doseq=True)
        fingerprint += f"?{query_str}"
    
    return fingerprint.lower()
