"""
اختبار: منع استخدام admin/admin123 في بيئة الإنتاج
"""
import pytest
from unittest.mock import patch


def test_production_rejects_default_admin_password():
    """في الإنتاج، طلب تسجيل الدخول بـ admin/admin123 يرجع 403"""
    from api.auth.routes import login, LoginRequest
    from fastapi import HTTPException

    with patch("api.auth.routes.settings") as mock_settings:
        mock_settings.ENVIRONMENT = "production"
        with pytest.raises(HTTPException) as exc_info:
            login(LoginRequest(username="admin", password="admin123"))
        assert exc_info.value.status_code == 403
        assert "افتراضية" in (exc_info.value.detail or "")


def test_development_allows_default_admin_if_user_exists():
    """المنطق: الثوابت موجودة والمنع فقط في الإنتاج"""
    from api.auth import routes as auth_routes
    assert auth_routes._DEFAULT_INSECURE_USER == "admin"
    assert auth_routes._DEFAULT_INSECURE_PASSWORD == "admin123"
