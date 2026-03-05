import requests
import os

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
