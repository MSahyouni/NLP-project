#!/usr/bin/env python
"""
سكريبت اختبار مصادر RSS
Test RSS Sources Script

يختبر كل مصدر RSS ويتحقق من توفره وصحته
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.venv_guard import require_venv

require_venv()

import requests
import feedparser
from typing import Dict, List, Tuple
from urllib.parse import urlparse
from configs.settings import settings

# ألوان الطباعة
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
BLUE = "\033[94m"
RESET = "\033[0m"
BOLD = "\033[1m"


def print_header(text: str):
    """طباعة عنوان بألوان"""
    print(f"\n{BOLD}{BLUE}{'='*60}{RESET}")
    print(f"{BOLD}{BLUE}{text:^60}{RESET}")
    print(f"{BOLD}{BLUE}{'='*60}{RESET}\n")


def print_success(text: str):
    """طباعة رسالة نجاح"""
    print(f"{GREEN}✅ {text}{RESET}")


def print_error(text: str):
    """طباعة رسالة خطأ"""
    print(f"{RED}❌ {text}{RESET}")


def print_warning(text: str):
    """طباعة رسالة تحذير"""
    print(f"{YELLOW}⚠️  {text}{RESET}")


def print_info(text: str):
    """طباعة معلومة"""
    print(f"{BLUE}ℹ️  {text}{RESET}")


def test_rss_source(url: str, timeout: int = 10) -> Tuple[bool, str, Dict]:
    """
    اختبار مصدر RSS واحد
    
    Args:
        url: رابط RSS
        timeout: المهلة الزمنية بالثواني
        
    Returns:
        (نجح، الرسالة، البيانات)
    """
    try:
        # محاولة جلب المصدر
        print_info(f"Testing: {url}")
        
        response = requests.get(url, timeout=timeout, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        response.raise_for_status()
        
        # محاولة تحليل RSS
        feed = feedparser.parse(response.content)
        
        # التحقق من صحة الـ Feed
        if not feed.entries:
            return False, "No entries found in feed", {}
        
        # حساب الإحصائيات
        stats = {
            'status_code': response.status_code,
            'entries_count': len(feed.entries),
            'feed_title': feed.feed.get('title', 'N/A'),
            'first_entry': feed.entries[0].title if feed.entries else 'N/A',
            'content_type': response.headers.get('content-type', 'N/A'),
        }
        
        msg = f"✓ {len(feed.entries)} entries | Title: {stats['feed_title']}"
        return True, msg, stats
        
    except requests.exceptions.Timeout:
        return False, "Request timeout", {'error': 'Timeout'}
    except requests.exceptions.ConnectionError as e:
        return False, f"Connection error: {str(e)[:50]}", {'error': 'ConnectionError'}
    except requests.exceptions.HTTPError as e:
        return False, f"HTTP Error {e.response.status_code}", {'error': f'HTTP{e.response.status_code}'}
    except Exception as e:
        return False, f"Parse error: {str(e)[:50]}", {'error': type(e).__name__}


def categorize_sources(sources: List[str]) -> Dict[str, List[str]]:
    """
    تصنيف المصادر حسب اللغة
    
    Args:
        sources: قائمة روابط RSS
        
    Returns:
        قاموس مصنف
    """
    categories = {
        'Arabic': [],
        'English': [],
        'French': [],
        'Spanish': [],
        'Chinese': [],
        'Russian': [],
        'Turkish': [],
        'Other': []
    }
    
    language_keywords = {
        'Arabic': ['arabic', 'ar/', '/ar', 'عربي'],
        'English': ['english', 'en/', '/en', 'news'],
        'French': ['fr/', 'french', '/fr', 'français'],
        'Spanish': ['es/', 'mundo', 'español'],
        'Chinese': ['cn/', 'chinese', 'xinhua', 'cgtn'],
        'Russian': ['ru/', 'russian', 'tass', 'moscow'],
        'Turkish': ['tr/', 'turkish', 'anadolu'],
    }
    
    for url in sources:
        url_lower = url.lower()
        found = False
        
        for lang, keywords in language_keywords.items():
            if any(kw in url_lower for kw in keywords):
                categories[lang].append(url)
                found = True
                break
        
        if not found:
            categories['Other'].append(url)
    
    return categories


def main():
    """الدالة الرئيسية"""
    sources = settings.RSS_SOURCES
    
    print_header("🌍 اختبار مصادر RSS متعددة اللغات")
    print_info(f"عدد المصادر: {len(sources)}")
    print_info(f"المهلة الزمنية: 10 ثوان لكل مصدر\n")
    
    # تصنيف المصادر
    categories = categorize_sources(sources)
    
    # تخزين النتائج
    results = {
        'total': len(sources),
        'success': 0,
        'failed': 0,
        'by_category': {},
        'failed_sources': []
    }
    
    # اختبار كل مصدر
    for idx, url in enumerate(sources, 1):
        # تحديد اللغة
        lang = 'Unknown'
        for cat, urls in categories.items():
            if url in urls:
                lang = cat
                break
        
        print(f"[{idx}/{len(sources)}] {lang:15} -> {url[:50]}...", end=" ")
        
        success, message, stats = test_rss_source(url)
        
        if success:
            print_success(message)
            results['success'] += 1
            if lang not in results['by_category']:
                results['by_category'][lang] = {'success': 0, 'failed': 0}
            results['by_category'][lang]['success'] += 1
        else:
            print_error(message)
            results['failed'] += 1
            results['failed_sources'].append((url, message))
            if lang not in results['by_category']:
                results['by_category'][lang] = {'success': 0, 'failed': 0}
            results['by_category'][lang]['failed'] += 1
    
    # طباعة الملخص
    print_header("📊 ملخص النتائج")
    
    success_rate = (results['success'] / results['total'] * 100) if results['total'] > 0 else 0
    print_info(f"إجمالي المصادر: {results['total']}")
    print_success(f"المصادر النشطة: {results['success']}")
    print_error(f"المصادر المعطلة: {results['failed']}")
    print_info(f"نسبة النجاح: {success_rate:.1f}%\n")
    
    # نتائج حسب اللغة
    if results['by_category']:
        print(f"{BOLD}النتائج حسب اللغة:{RESET}")
        print(f"{'اللغة':<20} {'نشط':<10} {'معطل':<10} {'المجموع':<10}")
        print("-" * 50)
        for lang in sorted(results['by_category'].keys()):
            data = results['by_category'][lang]
            total = data['success'] + data['failed']
            print(f"{lang:<20} {data['success']:<10} {data['failed']:<10} {total:<10}")
    
    # المصادر المعطلة
    if results['failed_sources']:
        print(f"\n{YELLOW}المصادر المعطلة:{RESET}")
        for url, error in results['failed_sources']:
            print(f"  • {url}")
            print(f"    السبب: {error}\n")
    
    # اقتراحات
    if results['failed'] > 0:
        print(f"\n{YELLOW}اقتراحات:{RESET}")
        print("  1. تحقق من اتصالك بالإنترنت")
        print("  2. بعض المصادر قد تتطلب VPN")
        print("  3. جرب الوصول المباشر للرابط في المتصفح")
        print("  4. قد يكون المصدر قد عطل أو غيّر عنوانه\n")
    
    # الخروج
    if results['failed'] == 0:
        print_success("جميع المصادر تعمل بنجاح! 🎉")
        return 0
    else:
        print_warning(f"{results['failed']} مصادر تحتاج مراجعة")
        return 1


if __name__ == "__main__":
    sys.exit(main())
