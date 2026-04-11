#!/usr/bin/env python3
"""
CI Check Script
سكربت للتحقق من بيئة نظيفة قبل CI/CD

يستخدم للتحقق من:
1. تثبيت المتطلبات
2. تشغيل الاختبارات
3. فحص الاستيراد الأساسي
"""

import sys
import subprocess
import importlib.util
import os

API_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if API_DIR not in sys.path:
    sys.path.insert(0, API_DIR)

from scripts.venv_guard import require_venv

require_venv()


def check_requirements():
    """التحقق من تثبيت المتطلبات الأساسية"""
    print("🔍 التحقق من المتطلبات الأساسية...")
    
    required_packages = [
        "fastapi",
        "pydantic",
        "sqlalchemy",
        "slowapi",  # مهم للاختبارات
        "pytest",
    ]
    
    missing = []
    for package in required_packages:
        try:
            __import__(package)
            print(f"  ✅ {package}")
        except ImportError:
            missing.append(package)
            print(f"  ❌ {package} - غير مثبت")
    
    if missing:
        print(f"\n⚠️  المتطلبات المفقودة: {', '.join(missing)}")
        print("   Windows: .venv\\Scripts\\python -m pip install -r requirements.txt")
        print("   Linux/macOS: .venv/bin/python -m pip install -r requirements.txt")
        return False
    
    print("✅ جميع المتطلبات الأساسية مثبتة")
    return True


def check_imports():
    """التحقق من استيراد الوحدات الأساسية"""
    print("\n🔍 التحقق من الاستيراد الأساسي...")
    
    modules = [
        "api.main",
        "configs.settings",
        "core.storage.database",
    ]
    
    failed = []
    for module in modules:
        try:
            spec = importlib.util.find_spec(module)
            if spec is None:
                raise ImportError(f"Module {module} not found")
            print(f"  ✅ {module}")
        except Exception as e:
            failed.append((module, str(e)))
            print(f"  ❌ {module} - {e}")
    
    if failed:
        print(f"\n⚠️  فشل استيراد {len(failed)} وحدة")
        return False
    
    print("✅ جميع الوحدات الأساسية قابلة للاستيراد")
    return True


def check_settings():
    """التحقق من إعدادات النظام"""
    print("\n🔍 التحقق من إعدادات النظام...")
    
    try:
        from configs.settings import settings
        
        # التحقق من ENVIRONMENT
        env = settings.ENVIRONMENT
        print(f"  ✅ ENVIRONMENT = {env}")
        
        # في بيئة test/development، DEBUG يجب أن يكون True
        if env in ["test", "development"]:
            if not settings.DEBUG:
                print(f"  ⚠️  DEBUG=False في بيئة {env} (متوقع DEBUG=True)")
            else:
                print(f"  ✅ DEBUG = {settings.DEBUG}")
        
        # التحقق من JWT_SECRET_KEY (يجب أن يكون آمن في production فقط)
        if env == "production":
            if settings.JWT_SECRET_KEY == "CHANGE_THIS_SECRET_KEY":
                print("  ⚠️  JWT_SECRET_KEY غير آمن في production!")
                return False
            print("  ✅ JWT_SECRET_KEY آمن")
        else:
            print("  ✅ JWT_SECRET_KEY (لا يلزم التحقق في test/development)")
        
        return True
    except Exception as e:
        print(f"  ❌ خطأ في تحميل الإعدادات: {e}")
        return False


def run_tests():
    """تشغيل الاختبارات"""
    print("\n🧪 تشغيل الاختبارات...")
    
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "-v", "--tb=short"],
            capture_output=True,
            text=True,
            timeout=300  # 5 دقائق
        )
        
        print(result.stdout)
        if result.stderr:
            print("STDERR:", result.stderr)
        
        if result.returncode == 0:
            print("✅ جميع الاختبارات نجحت")
            return True
        else:
            print(f"❌ فشلت الاختبارات (exit code: {result.returncode})")
            return False
    except subprocess.TimeoutExpired:
        print("❌ انتهت مهلة الاختبارات (5 دقائق)")
        return False
    except Exception as e:
        print(f"❌ خطأ في تشغيل الاختبارات: {e}")
        return False


def main():
    """الدالة الرئيسية"""
    print("=" * 60)
    print("CI Check - فحص بيئة نظيفة")
    print("=" * 60)
    
    checks = [
        ("المتطلبات", check_requirements),
        ("الاستيراد", check_imports),
        ("الإعدادات", check_settings),
    ]
    
    results = {}
    for name, check_func in checks:
        try:
            results[name] = check_func()
        except Exception as e:
            print(f"❌ خطأ في {name}: {e}")
            results[name] = False
    
    # عرض النتائج
    print("\n" + "=" * 60)
    print("النتائج:")
    print("=" * 60)
    
    all_passed = True
    for name, passed in results.items():
        status = "✅ نجح" if passed else "❌ فشل"
        print(f"  {name}: {status}")
        if not passed:
            all_passed = False
    
    # اختياري: تشغيل الاختبارات
    if all_passed:
        print("\n" + "=" * 60)
        run_tests_choice = input("هل تريد تشغيل الاختبارات؟ (y/n): ").strip().lower()
        if run_tests_choice == 'y':
            test_passed = run_tests()
            all_passed = all_passed and test_passed
    
    print("\n" + "=" * 60)
    if all_passed:
        print("✅ جميع الفحوصات نجحت!")
        return 0
    else:
        print("❌ بعض الفحوصات فشلت")
        return 1


if __name__ == "__main__":
    sys.exit(main())
