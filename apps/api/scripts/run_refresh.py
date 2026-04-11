import requests
import os
import sys

API_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if API_DIR not in sys.path:
    sys.path.insert(0, API_DIR)

from scripts.venv_guard import require_venv

require_venv()

URL = os.environ.get('BASE_URL', 'http://127.0.0.1:8000')
endpoint = f"{URL}/documents/refresh"
print(f"POST {endpoint} (this can take several minutes)...")
try:
    resp = requests.post(endpoint, timeout=2400)
    print('Status:', resp.status_code)
    try:
        print('Response JSON:', resp.json())
    except Exception:
        print('Response text:', resp.text[:1000])
except Exception as e:
    print('Request failed:', e)
