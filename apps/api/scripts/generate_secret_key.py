"""
Generate Secure JWT Secret Key
إنشاء مفتاح JWT آمن
"""

import os
import sys
import secrets

API_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if API_DIR not in sys.path:
    sys.path.insert(0, API_DIR)

from scripts.venv_guard import require_venv

require_venv()

def generate_secret_key():
    """إنشاء مفتاح JWT آمن"""
    key = secrets.token_urlsafe(32)
    print("=" * 60)
    print("🔑 مفتاح JWT آمن")
    print("=" * 60)
    print()
    print("انسخ هذا المفتاح إلى ملف .env:")
    print()
    print(f"JWT_SECRET_KEY={key}")
    print()
    print("=" * 60)
    return key

if __name__ == "__main__":
    generate_secret_key()

