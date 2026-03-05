"""
Generate Secure JWT Secret Key
إنشاء مفتاح JWT آمن
"""

import secrets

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

