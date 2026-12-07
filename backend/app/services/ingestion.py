"""
services/ingestion.py
=====================
Loads the processed CSV artifacts (produced by the ETL scripts) into the
application database so the API can serve real, source-attributed data.

This is the local-development path. In production the same tables are populated
by the scheduled data.gov.in ingestion pipeline.

The loader is idempotent: running it twice will not duplicate rows.
"""

import glob
import threading
from datetime import datetime, timezone

import pandas as pd
from sqlalchemy.orm import Session

from app.core.config import BASE_DIR
from app.database.session import SessionLocal, engine
from app.models.air_quality import (
    Base, DataSource, MonitoringStation, AirQualityObservation, IngestionLog,
)

PROCESSED_DIR = BASE_DIR / "data" / "processed"

_LOAD_LOCK = threading.Lock()


def _latest(path_pattern: str):
    files = sorted(glob.glob(path_pattern))
    return files[-1] if files else None


def _clean(value, default=None):
    """Convert pandas NaN/NaT to ``default``; leave real values untouched."""
    if value is None or pd.isna(value):
        return default
    return value


def _clean_str(value, default=None):
    value = _clean(value)
    if value is None:
        return default
    text = str(value).strip()
    return text if text and text.lower() != "nan" else default


def _to_bool(value, default=True):
    """Parse a CSV boolean (``True``/``False``) without bool("False") pitfalls."""
    value = _clean(value)
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "y"}


def load_data(db: Session) -> dict:
    """Load all processed CSVs into the database. Returns a summary dict."""
    Base.metadata.create_all(bind=engine)

    with _LOAD_LOCK:
        existing = db.query(AirQualityObservation).count()
        if existing:
            return {"stations": 0, "observations": 0, "skipped": existing}

        try:
            return _load_data(db)
        except Exception:
            db.rollback()
            raise


def _load_data(db: Session) -> dict:
    # --- Data source record (only once) ---
    if db.query(DataSource).count() == 0:
        db.add(DataSource(
            name="Real time Air Quality Index from various locations (CPCB)",
            url=("https://api.data.gov.in/resource/"
                 "3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69"),
            license="Government Open Data License - India (GODL)",
            frequency="hourly (live snapshot)",
            coverage="All India (CPCB monitoring stations)",
        ))
        db.flush()

    # --- Stations ---
    stations_file = _latest(str(PROCESSED_DIR / "monitoring_stations.csv"))
    stations = {}
    if stations_file:
        st = pd.read_csv(stations_file)
        existing_ids = {r[0] for r in db.query(MonitoringStation.station_id).all()}
        for _, r in st.iterrows():
            station_id = _clean_str(r.get("station_id"))
            if not station_id or station_id in existing_ids:
                continue
            obj = MonitoringStation(
                station_id=station_id,
                station_name=_clean_str(r.get("station_name"), station_id),
                state=_clean_str(r.get("state"), "Unknown"),
                city=_clean_str(r.get("city"), "Unknown"),
                latitude=_clean(r.get("latitude")),
                longitude=_clean(r.get("longitude")),
                n_pollutants_reported=int(_clean(r.get("n_pollutants_reported"), 0) or 0),
                last_update=_clean_str(r.get("last_update")),
            )
            db.add(obj)
            existing_ids.add(station_id)
            stations[station_id] = obj
        db.flush()

    # --- Observations ---
    obs_file = _latest(str(PROCESSED_DIR / "india_air_quality.csv"))
    n_obs = 0
    if obs_file:
        df = pd.read_csv(obs_file, parse_dates=["timestamp", "retrieval_timestamp"])
        existing_obs = {r[0] for r in db.query(AirQualityObservation.observation_id).all()}
        for _, r in df.iterrows():
            observation_id = _clean_str(r.get("observation_id"))
            if not observation_id or observation_id in existing_obs:
                continue
            station_id = _clean_str(r.get("station_id"))
            obj = AirQualityObservation(
                observation_id=observation_id,
                timestamp=_clean(r.get("timestamp")),
                country=_clean_str(r.get("country"), "India"),
                state=_clean_str(r.get("state"), "Unknown"),
                city=_clean_str(r.get("city"), "Unknown"),
                station_name=_clean_str(r.get("station_name"), station_id or "Unknown"),
                # Only link to known stations to keep the FK valid.
                station_id=station_id if station_id in stations else None,
                latitude=_clean(r.get("latitude")),
                longitude=_clean(r.get("longitude")),
                pollutant=_clean_str(r.get("pollutant"), "Unknown"),
                pollutant_value=_clean(r.get("pollutant_value")),
                unit=_clean_str(r.get("unit")),
                reported_aqi=_clean(r.get("reported_aqi")),
                calculated_aqi=_clean(r.get("overall_aqi")),
                aqi_category=_clean_str(r.get("overall_aqi_category")),
                data_quality_status=_clean_str(r.get("data_quality_status"), "UNKNOWN"),
                aqi_usable=_to_bool(r.get("aqi_usable"), True),
                data_source=_clean_str(r.get("data_source")),
                retrieval_timestamp=_clean(r.get("retrieval_timestamp")),
                subindices_json=_clean_str(r.get("subindices_json")),
            )
            db.add(obj)
            existing_obs.add(observation_id)
            n_obs += 1
        db.flush()

    # --- Ingestion log ---
    db.add(IngestionLog(
        source_name="CPCB via data.gov.in (processed CSV)",
        source_url=str(obs_file) if obs_file else "",
        record_count=n_obs,
        retrieval_timestamp=datetime.now(timezone.utc).replace(tzinfo=None),
        status="loaded",
        message=f"Loaded {n_obs} observations from processed CSVs.",
    ))
    db.commit()

    return {
        "stations": len(stations),
        "observations": n_obs,
    }


if __name__ == "__main__":
    db = SessionLocal()
    try:
        summary = load_data(db)
        print("Ingestion summary:", summary)
    finally:
        db.close()
