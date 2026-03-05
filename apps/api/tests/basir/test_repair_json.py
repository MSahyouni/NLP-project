"""Quick test for _repair_truncated_json."""
import json
from core.ai.client import _extract_json, _repair_truncated_json

def test_repair_truncated():
    # Truncated at end of array
    trunc1 = '{"flags": [{"id":"a"}, {"id":"b"}'
    r1 = _repair_truncated_json(trunc1)
    assert r1 is not None
    d = json.loads(r1)
    assert len(d["flags"]) == 2
    # Truncated before closing
    trunc2 = '{"narratives": [{"id":"x"}]'
    r2 = _repair_truncated_json(trunc2)
    assert r2 is not None
    json.loads(r2)
    print("OK")

if __name__ == "__main__":
    test_repair_truncated()


def test_extract_json_from_markdown_fence():
    raw = """```json
{\"ok\": true, \"items\": [1, 2, 3]}
```"""
    payload = _extract_json(raw)
    parsed = json.loads(payload)
    assert parsed["ok"] is True
    assert parsed["items"] == [1, 2, 3]


def test_extract_json_from_mixed_text():
    raw = "تحليل سريع:\n{\"score\": 0.91, \"label\": \"high\"}\nنهاية الرد"
    payload = _extract_json(raw)
    parsed = json.loads(payload)
    assert parsed["label"] == "high"
