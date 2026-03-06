"""Unit tests for intel service cache behavior."""

from unittest.mock import MagicMock

from core.intel import service as intel_service


def test_signal_aggregation_cache_hit_skips_builder(monkeypatch):
    session = MagicMock()
    cached_payload = {"cached": True, "value": 1}
    called = {"build": 0}

    def fake_get_cached_json(key: str):
        assert key == "intel:signals:24:200"
        return cached_payload

    def fake_build_signal_aggregation(*args, **kwargs):
        called["build"] += 1
        return {"cached": False}

    monkeypatch.setattr(intel_service, "get_cached_json", fake_get_cached_json)
    monkeypatch.setattr(intel_service, "build_signal_aggregation", fake_build_signal_aggregation)

    result = intel_service.get_signal_aggregation_cached(session)

    assert result == cached_payload
    assert called["build"] == 0


def test_signal_aggregation_force_refresh_rebuilds_and_sets_cache(monkeypatch):
    session = MagicMock()
    writes = []

    def fake_get_cached_json(key: str):
        assert key == "intel:signals:24:200"
        return {"cached": True, "value": 10}

    def fake_set_cached_json(key: str, value: dict, ttl_seconds: int = 0):
        writes.append((key, value, ttl_seconds))

    def fake_build_signal_aggregation(*args, **kwargs):
        return {"cached": False, "value": 99}

    monkeypatch.setattr(intel_service, "get_cached_json", fake_get_cached_json)
    monkeypatch.setattr(intel_service, "set_cached_json", fake_set_cached_json)
    monkeypatch.setattr(intel_service, "build_signal_aggregation", fake_build_signal_aggregation)

    result = intel_service.get_signal_aggregation_cached(session, force_refresh=True)

    assert result == {"cached": False, "value": 99}
    assert len(writes) == 1
    assert writes[0][0] == "intel:signals:24:200"
    assert writes[0][2] == intel_service._CACHE_TTL["signals"]


def test_explainability_cache_miss_builds_and_writes_prefixed_key(monkeypatch):
    session = MagicMock()
    writes = []

    monkeypatch.setattr(intel_service, "get_cached_json", lambda key: None)

    def fake_set_cached_json(key: str, value: dict, ttl_seconds: int = 0):
        writes.append((key, value, ttl_seconds))

    monkeypatch.setattr(intel_service, "set_cached_json", fake_set_cached_json)
    monkeypatch.setattr(
        intel_service,
        "build_explainability_payload",
        lambda *args, **kwargs: {"generated_at": "2026-03-05T00:00:00", "signal_overview": {}},
    )

    result = intel_service.get_explainability_cached(session, hours=24)

    assert result["generated_at"] == "2026-03-05T00:00:00"
    assert len(writes) == 1
    assert writes[0][0] == "intel:explainability:24"
    assert writes[0][2] == intel_service._CACHE_TTL["explainability"]


def test_force_refresh_counter_increments(monkeypatch):
    session = MagicMock()

    monkeypatch.setattr(intel_service, "build_signal_aggregation", lambda *args, **kwargs: {"ok": True})
    monkeypatch.setattr(intel_service, "set_cached_json", lambda *args, **kwargs: None)

    before = intel_service.get_cache_diagnostics()["counters"]["force_refreshes"]
    intel_service.get_signal_aggregation_cached(session, force_refresh=True)
    after = intel_service.get_cache_diagnostics()["counters"]["force_refreshes"]

    assert after >= before + 1


def test_cache_diagnostics_hit_ratio_fields(monkeypatch):
    session = MagicMock()
    writes = []

    monkeypatch.setattr(intel_service, "set_cached_json", lambda *args, **kwargs: writes.append(args))
    monkeypatch.setattr(intel_service, "build_signal_aggregation", lambda *args, **kwargs: {"ok": True})

    # First call: miss then set
    monkeypatch.setattr(intel_service, "get_cached_json", lambda key: None)
    intel_service.get_signal_aggregation_cached(session, hours=2, limit=50)

    # Second call: hit
    monkeypatch.setattr(intel_service, "get_cached_json", lambda key: {"ok": True})
    intel_service.get_signal_aggregation_cached(session, hours=2, limit=50)

    diag = intel_service.get_cache_diagnostics()
    assert "hit_ratio" in diag["counters"]
    ratio = diag["counters"]["hit_ratio"]
    assert ratio is None or 0.0 <= ratio <= 1.0

    key_stats = diag["per_key"].get("signals:2:50")
    assert key_stats is not None
    assert "hit_ratio" in key_stats
    key_ratio = key_stats["hit_ratio"]
    assert key_ratio is None or 0.0 <= key_ratio <= 1.0
