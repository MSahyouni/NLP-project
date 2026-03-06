"""Integration tests for intel sprint endpoints."""

import pytest
from httpx import ASGITransport, AsyncClient

from api.main import app


def _get_client() -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver")


@pytest.mark.asyncio
async def test_intel_aggregate_signals_endpoint_shape():
    async with _get_client() as client:
        response = await client.get("/api/intel/signals/aggregate", params={"hours": 24, "limit": 100})
    if response.status_code == 401:
        pytest.skip("Auth required")
    assert response.status_code == 200
    data = response.json()
    assert "generated_at" in data
    assert "signals" in data
    assert "by_type" in data
    assert "by_severity" in data


@pytest.mark.asyncio
async def test_intel_feed_digest_endpoint_shape():
    async with _get_client() as client:
        response = await client.get("/api/intel/feeds/digest", params={"hours": 24, "per_source_limit": 3})
    if response.status_code == 401:
        pytest.skip("Auth required")
    assert response.status_code == 200
    data = response.json()
    assert "total_sources" in data
    assert "total_items" in data
    assert "sources" in data
    assert isinstance(data["sources"], list)


@pytest.mark.asyncio
async def test_intel_explainability_endpoint_shape():
    async with _get_client() as client:
        response = await client.get("/api/intel/explainability", params={"hours": 24})
    if response.status_code == 401:
        pytest.skip("Auth required")
    assert response.status_code == 200
    data = response.json()
    assert "signal_overview" in data
    assert "data_freshness" in data
    assert "alert_explanations" in data
    assert "event_explanations" in data


@pytest.mark.asyncio
async def test_intel_explainability_force_refresh_endpoint_shape():
    async with _get_client() as client:
        response = await client.get("/api/intel/explainability", params={"hours": 24, "force_refresh": True})
    if response.status_code == 401:
        pytest.skip("Auth required")
    assert response.status_code == 200
    data = response.json()
    assert "generated_at" in data
    assert "signal_overview" in data


@pytest.mark.asyncio
async def test_intel_cache_diagnostics_endpoint_shape():
    async with _get_client() as client:
        response = await client.get("/api/intel/cache/diagnostics")
    if response.status_code == 401:
        pytest.skip("Auth required")
    assert response.status_code == 200
    data = response.json()
    assert "generated_at" in data
    assert "ttl_seconds" in data
    assert "counters" in data
    assert "per_key" in data
    assert "hit_ratio" in data["counters"]


@pytest.mark.asyncio
async def test_intel_cii_country_scores_endpoint_shape():
    async with _get_client() as client:
        response = await client.get("/api/intel/cii/country-scores", params={"hours": 24})
    if response.status_code == 401:
        pytest.skip("Auth required")
    assert response.status_code == 200
    data = response.json()
    assert "countries" in data
    assert "method" in data


@pytest.mark.asyncio
async def test_intel_correlation_endpoint_shape():
    async with _get_client() as client:
        response = await client.get("/api/intel/correlation/analyze", params={"hours": 24, "min_signal_types": 3})
    if response.status_code == 401:
        pytest.skip("Auth required")
    assert response.status_code == 200
    data = response.json()
    assert "correlations" in data
    assert "keyword_spikes" in data


@pytest.mark.asyncio
async def test_intel_anomaly_baseline_endpoint_shape():
    async with _get_client() as client:
        response = await client.get("/api/intel/anomaly/baseline", params={"lookback_days": 90, "window_hours": 24})
    if response.status_code == 401:
        pytest.skip("Auth required")
    assert response.status_code == 200
    data = response.json()
    assert "anomalies" in data
    assert "thresholds" in data


@pytest.mark.asyncio
async def test_intel_maps_and_variants_catalog_endpoint_shape():
    async with _get_client() as client:
        maps_res = await client.get("/api/intel/maps/catalog")
        variants_res = await client.get("/api/intel/variants/catalog")
    if maps_res.status_code == 401 or variants_res.status_code == 401:
        pytest.skip("Auth required")
    assert maps_res.status_code == 200
    assert variants_res.status_code == 200
    maps_data = maps_res.json()
    variants_data = variants_res.json()
    assert "engines" in maps_data
    assert "layers" in maps_data
    assert "variants" in variants_data
