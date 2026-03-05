"""
Basic API Tests
اختبارات أساسية للـ API
"""


def test_root():
    """اختبار نقطة البداية"""
    # Call the endpoint function directly to avoid ASGI test client issues in this env
    from api.main import root
    data = root()
    assert data["project"] == "Basir-OSINT"
    assert data["status"] == "running"


def test_health_check():
    """اختبار فحص الحالة"""
    # Call the endpoint function directly to avoid ASGI test client issues in this env
    from api.main import health_check
    data = health_check()
    assert data["status"] == "healthy"

