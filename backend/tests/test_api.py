"""
tests/test_api.py
=================
Smoke tests for the FastAPI backend using TestClient.
"""

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_root():
    r = client.get("/")
    assert r.status_code == 200
    assert "service" in r.json()


def test_health():
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["records"] > 0
    print("Health:", body)


def test_coverage():
    r = client.get("/api/v1/coverage")
    assert r.status_code == 200
    body = r.json()
    assert body["n_states"] > 0
    assert body["n_cities"] > 0
    assert body["n_stations"] > 0
    assert body["n_records"] > 0
    assert len(body["pollutants"]) > 0
    print("Coverage:", {k: body[k] for k in ["n_states","n_cities","n_stations","n_records","stale"]})
    print("  pollutants:", body["pollutants"])


def test_states():
    r = client.get("/api/v1/states")
    assert r.status_code == 200
    states = r.json()
    assert len(states) > 0
    print("States count:", len(states), "sample:", states[:5])


def test_cities():
    r = client.get("/api/v1/cities?state=Bihar")
    assert r.status_code == 200
    cities = r.json()
    assert len(cities) > 0
    print("Bihar cities count:", len(cities), "sample:", cities[:5])


def test_pollutants():
    r = client.get("/api/v1/pollutants")
    assert r.status_code == 200
    polls = r.json()
    assert "PM2.5" in polls
    print("Pollutants:", polls)


def test_stations():
    r = client.get("/api/v1/stations?state=Bihar")
    assert r.status_code == 200
    stations = r.json()
    assert len(stations) > 0
    print("Bihar stations count:", len(stations))


def test_air_quality_latest():
    r = client.get("/api/v1/air-quality/latest?state=Bihar&pollutant=PM2.5&limit=5")
    assert r.status_code == 200
    body = r.json()
    assert body["total"] > 0
    assert len(body["records"]) > 0
    rec = body["records"][0]
    assert "pollutant" in rec
    assert "pollutant_value" in rec
    print("Latest PM2.5 Bihar sample:", rec["station_name"], rec["pollutant_value"], rec["unit"])


def test_air_quality_city():
    r = client.get("/api/v1/air-quality/city/Buxar")
    assert r.status_code == 200
    body = r.json()
    assert body["total"] > 0
    print("Buxar records:", body["total"])


def test_air_quality_state():
    r = client.get("/api/v1/air-quality/state/Bihar")
    assert r.status_code == 200
    body = r.json()
    assert body["total"] > 0
    print("Bihar records:", body["total"])


def test_analytics_national():
    r = client.get("/api/v1/analytics/national")
    assert r.status_code == 200
    body = r.json()
    assert body["n_records"] > 0
    print("National stats:", body)


def test_pollutant_stats():
    r = client.get("/api/v1/pollutants/PM2.5/stats?state=Bihar")
    assert r.status_code == 200
    body = r.json()
    assert body["pollutant"] == "PM2.5"
    assert body["n_records"] > 0
    print("PM2.5 Bihar stats:", body)


def test_aqi_categories():
    r = client.get("/api/v1/aqi/categories")
    assert r.status_code == 200
    cats = r.json()
    assert len(cats) == 6
    print("AQI categories:", cats)


def test_data_export():
    r = client.get("/api/v1/data/export?pollutant=PM2.5&state=Bihar&limit=3".replace("&limit=3",""))
    assert r.status_code == 200
    body = r.json()
    assert body["count"] > 0
    print("Export count:", body["count"])


def test_404_city():
    r = client.get("/api/v1/air-quality/city/NonExistentCityXYZ")
    assert r.status_code == 404


if __name__ == "__main__":
    test_root()
    test_health()
    test_coverage()
    test_states()
    test_cities()
    test_pollutants()
    test_stations()
    test_air_quality_latest()
    test_air_quality_city()
    test_air_quality_state()
    test_analytics_national()
    test_pollutant_stats()
    test_aqi_categories()
    test_data_export()
    test_404_city()
    print("\nALL BACKEND TESTS PASSED")
