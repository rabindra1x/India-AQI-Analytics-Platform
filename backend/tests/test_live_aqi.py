"""
tests/test_live_aqi.py
======================
Tests for the live AQI module: CPCB sub-index math, normalisation, freshness
classification and the /api/v1/live/* endpoints.

The tests use the real stored CPCB observations already present in the local
database. No network access is required and no values are fabricated.
"""

from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import live_aqi_service
from app.services.aqi_calculator import (
    calculate_station_aqi,
    category_for_aqi,
    compute_sub_index,
)
from app.services.live_aqi_service import (
    LiveSourceNotConfigured,
    compute_freshness,
    fetch_provider_snapshot,
    normalize_records,
    utcnow_naive,
)

client = TestClient(app)


# ---------------------------------------------------------------------------
# CPCB calculator
# ---------------------------------------------------------------------------


def test_compute_sub_index_pm25_boundaries():
    assert compute_sub_index("PM2.5", 30)["sub_index"] == 50
    assert compute_sub_index("PM2.5", 60)["sub_index"] == 100
    assert compute_sub_index("PM2.5", 90)["sub_index"] == 200
    # Values above the top of the scale are capped at 500.
    capped = compute_sub_index("PM2.5", 900)
    assert capped["sub_index"] == 500
    assert capped["exceeds_scale"] is True


def test_compute_sub_index_rejects_invalid_values():
    assert compute_sub_index("PM2.5", None) is None
    assert compute_sub_index("PM2.5", -1) is None
    assert compute_sub_index("NOT_A_POLLUTANT", 10) is None


def test_category_boundaries():
    assert category_for_aqi(0) == "Good"
    assert category_for_aqi(50) == "Good"
    assert category_for_aqi(51) == "Satisfactory"
    assert category_for_aqi(200) == "Moderate"
    assert category_for_aqi(301) == "Very Poor"
    assert category_for_aqi(500) == "Severe"


def test_single_snapshot_is_insufficient_for_full_aqi():
    readings = [
        {"pollutant": "PM2.5", "value": 80, "observed_at": "2026-12-07T14:30:00"},
        {"pollutant": "PM10", "value": 120, "observed_at": "2026-12-07T14:30:00"},
        {"pollutant": "NO2", "value": 45, "observed_at": "2026-12-07T14:30:00"},
    ]
    # No stored history, so no 24-hour averaging period can be satisfied.
    result = calculate_station_aqi(readings, reference_time="2026-12-07T14:30:00")
    assert result["status"] == "insufficient_data"
    assert result["calculated_aqi"] is None
    assert result["sufficiency"]["minimum_met"] is False
    # Indicative sub-indices are still exposed for information.
    assert result["indicative_max_sub_index"] is not None


def test_full_aqi_with_satisfied_averaging_and_primary_pollutant():
    reference = datetime(2026, 12, 7, 14, 30)
    history = {}
    for pollutant, value in (("PM2.5", 80), ("PM10", 120), ("NO2", 45)):
        history[pollutant] = [
            {"timestamp": reference - timedelta(hours=hour), "value": value}
            for hour in range(18)
        ]
    readings = [
        {"pollutant": "PM2.5", "value": 80, "observed_at": reference.isoformat()},
        {"pollutant": "PM10", "value": 120, "observed_at": reference.isoformat()},
        {"pollutant": "NO2", "value": 45, "observed_at": reference.isoformat()},
    ]
    result = calculate_station_aqi(
        readings,
        history=history,
        reference_time=reference.isoformat(),
    )
    assert result["status"] == "calculated"
    assert result["calculated_aqi"] is not None
    assert result["sufficiency"]["minimum_met"] is True
    assert result["dominant_pollutant"] in {"PM2.5", "PM10", "NO2"}


def test_co_without_confirmed_unit_has_no_sub_index():
    readings = [
        {"pollutant": "PM2.5", "value": 80, "observed_at": "2026-12-07T14:30:00"},
        {"pollutant": "CO", "value": 36, "observed_at": "2026-12-07T14:30:00"},
    ]
    result = calculate_station_aqi(
        readings,
        reference_time="2026-12-07T14:30:00",
        co_unit_confirmed=False,
    )
    co = next(row for row in result["readings"] if row["pollutant"] == "CO")
    assert co["included_in_aqi"] is False
    # A sub-index would require applying mg/m3 breakpoints to a value whose
    # unit the feed does not declare, so none is produced.
    assert co["sub_index"] is None
    assert co["sub_index_indicative"] is None
    assert result["indicative_pollutant"] != "CO"


# ---------------------------------------------------------------------------
# Normalisation and freshness
# ---------------------------------------------------------------------------


def test_normalize_records_converts_ist_and_flags_co():
    raw = [
        {
            "country": "India",
            "state": "Delhi",
            "city": "Delhi",
            "station": "Test Station - DPCC",
            "last_update": "07-12-2026 20:00:00",
            "latitude": "28.61",
            "longitude": "77.20",
            "pollutant_id": "PM2.5",
            "min_value": "10",
            "max_value": "90",
            "avg_value": "45",
        },
        {
            "country": "India",
            "state": "Delhi",
            "city": "Delhi",
            "station": "Test Station - DPCC",
            "last_update": "07-12-2026 20:00:00",
            "latitude": "28.61",
            "longitude": "77.20",
            "pollutant_id": "CO",
            "min_value": "0.1",
            "max_value": "1.2",
            "avg_value": "0.6",
        },
        {
            # Duplicate of the first record.
            "country": "India",
            "state": "Delhi",
            "city": "Delhi",
            "station": "Test Station - DPCC",
            "last_update": "07-12-2026 20:00:00",
            "latitude": "28.61",
            "longitude": "77.20",
            "pollutant_id": "PM2.5",
            "min_value": "10",
            "max_value": "90",
            "avg_value": "45",
        },
        {
            # Invalid timestamp is skipped, not fabricated.
            "station": "Test Station - DPCC",
            "last_update": "not-a-date",
            "pollutant_id": "PM10",
            "avg_value": "100",
        },
    ]
    records, stats = normalize_records(raw, retrieval_time=utcnow_naive())
    assert stats["duplicates"] == 1
    assert stats["invalid_timestamp"] == 1
    assert len(records) == 2

    pm25 = next(record for record in records if record["pollutant"] == "PM2.5")
    # 20:00 IST == 14:30 UTC
    assert pm25["observed_at"] == datetime(2026, 12, 7, 14, 30)
    assert pm25["aqi_usable"] is True

    co = next(record for record in records if record["pollutant"] == "CO")
    assert co["aqi_usable"] is False
    assert co["unit"] == "unconfirmed"
    assert "co_unit_unconfirmed" in co["quality_flags"]


def test_compute_freshness_never_calls_old_data_live():
    now = datetime(2026, 12, 9, 12, 0)
    fresh = compute_freshness(
        now - timedelta(minutes=20),
        now - timedelta(minutes=15),
        now=now,
    )
    assert fresh["status"] == "latest"
    assert fresh["is_live"] is True

    delayed = compute_freshness(
        now - timedelta(hours=10),
        now - timedelta(hours=9),
        now=now,
    )
    assert delayed["is_live"] is False
    assert delayed["status"] == "delayed"

    stale = compute_freshness(
        now - timedelta(hours=60),
        now - timedelta(hours=59),
        now=now,
    )
    assert stale["is_live"] is False
    assert stale["status"] == "stale"

    unavailable = compute_freshness(
        now - timedelta(days=10),
        now - timedelta(days=10),
        now=now,
    )
    assert unavailable["status"] == "unavailable"
    assert "No current monitoring data" in unavailable["explanation"]


def test_provider_requires_api_key(monkeypatch):
    monkeypatch.setattr(live_aqi_service, "DATA_GOV_IN_API_KEY", None)
    with pytest.raises(LiveSourceNotConfigured):
        fetch_provider_snapshot()


# ---------------------------------------------------------------------------
# Live endpoints
# ---------------------------------------------------------------------------


def test_live_status_endpoint():
    response = client.get("/api/v1/live/status")
    assert response.status_code == 200
    body = response.json()
    assert body["data"]["n_stations"] > 0
    assert body["source"]["provider"].startswith("Central Pollution Control Board")
    assert body["source"]["official_aqi_in_feed"] is False
    assert "freshness" in body["data"]
    assert isinstance(body["warnings"], list)
    assert response.headers.get("cache-control", "").startswith("no-store")


def test_live_locations_states_cities():
    locations = client.get("/api/v1/live/locations")
    assert locations.status_code == 200
    assert len(locations.json()["states"]) > 0

    states = client.get("/api/v1/live/states").json()
    assert states["count"] > 0

    cities = client.get("/api/v1/live/cities?query=Delhi")
    assert cities.status_code == 200
    assert cities.json()["count"] > 0


def test_live_station_detail_and_history():
    page = client.get("/api/v1/live/stations?limit=1").json()
    assert page["total"] > 0
    station_id = page["stations"][0]["station_id"]

    detail = client.get(f"/api/v1/live/station/{station_id}")
    assert detail.status_code == 200
    body = detail.json()
    assert body["station_id"] == station_id
    assert body["observation_time"] is not None
    assert "freshness" in body
    assert "pollutants" in body

    history = client.get(
        f"/api/v1/live/history?station_id={station_id}&hours=720"
    )
    assert history.status_code == 200
    history_body = history.json()
    assert history_body["station_id"] == station_id
    assert "series" in history_body


def test_live_missing_station_returns_404():
    response = client.get("/api/v1/live/station/ThisStationDoesNotExistXYZ")
    assert response.status_code == 404


def test_live_missing_city_returns_no_fabricated_data():
    response = client.get("/api/v1/live/aqi?query=NoSuchCityXYZ")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 0
    assert body["stations"] == []
    assert body["aggregation"] == "none"


def test_live_nearest_station_returns_real_distance():
    response = client.get("/api/v1/live/nearest-station?lat=28.6139&lon=77.2090")
    assert response.status_code == 200
    body = response.json()
    assert body["count"] > 0
    nearest = body["nearest"]
    assert nearest is not None
    assert nearest["distance_km"] >= 0
    assert "does not measure the air at the user's exact location" in body["disclaimer"]
    # The nearest station may be stale; the response distinguishes the nearest
    # station with recent data rather than relabelling stale data as current.
    assert "nearest_with_recent_data" in body


def test_live_pollutants_metadata():
    response = client.get("/api/v1/live/pollutants")
    assert response.status_code == 200
    body = response.json()
    names = {item["pollutant"] for item in body["pollutants"]}
    assert {"PM2.5", "PM10", "NO2", "SO2", "CO", "O3"}.issubset(names)
    co = next(item for item in body["pollutants"] if item["pollutant"] == "CO")
    assert co["included_in_aqi"] is False
