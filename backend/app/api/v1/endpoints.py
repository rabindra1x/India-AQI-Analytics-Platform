"""
api/v1/endpoints.py
===================
FastAPI REST endpoints for the India Air Quality Analytics platform.
All data served is real CPCB data loaded from processed CSVs.
"""

import csv
import io
import json
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.core.config import BASE_DIR
from app.database.session import get_db, init_db
from app.services.ingestion import load_data
from app.services.analytics import (
    pollutant_stats, all_pollutant_stats, national_stats, state_list,
    city_list, state_overview, state_detail, city_detail, station_aqi_summary,
)
from app.services.aqi import AQI_CATEGORIES
from app.schemas.air_quality import (
    ObservationPage, StationOut, CoverageOut, PollutantStatOut,
    StateDetailOut, StateOverviewOut, CityDetailOut, AQICategoryOut,
    StationAQIOut,
)
from app.models.air_quality import AirQualityObservation, MonitoringStation

router = APIRouter()

VALIDATION_REPORT = BASE_DIR / "data" / "processed" / "validation_report.json"


def _load_once(db: Session):
    """Ensure the schema exists and data is loaded (both idempotent)."""
    # The lifespan hook normally creates the tables, but tests and some ASGI
    # servers build the app without running it, so make this self-contained.
    init_db()
    if db.query(AirQualityObservation).count() == 0:
        load_data(db)


def _apply_filters(q, state=None, city=None, station=None, pollutant=None,
                   from_date=None, to_date=None):
    if state:
        q = q.filter(AirQualityObservation.state == state)
    if city:
        q = q.filter(AirQualityObservation.city == city)
    if station:
        q = q.filter(AirQualityObservation.station_name.ilike(f"%{station}%"))
    if pollutant:
        q = q.filter(AirQualityObservation.pollutant == pollutant)
    if from_date:
        q = q.filter(AirQualityObservation.timestamp >= from_date)
    if to_date:
        q = q.filter(AirQualityObservation.timestamp <= to_date)
    return q


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------
@router.get("/health", tags=["System"])
def health(db: Session = Depends(get_db)):
    _load_once(db)
    n = db.query(AirQualityObservation).count()
    return {"status": "ok", "records": n, "service": "India Air Quality Analytics"}


# ---------------------------------------------------------------------------
# Coverage
# ---------------------------------------------------------------------------
@router.get("/coverage", response_model=CoverageOut, tags=["Coverage"])
def coverage(db: Session = Depends(get_db)):
    _load_once(db)
    stats = national_stats(db)
    latest = db.query(AirQualityObservation.timestamp).order_by(
        AirQualityObservation.timestamp.desc()).first()
    age_min = None
    if latest and latest[0]:
        ts = latest[0]
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        age_min = (datetime.now(timezone.utc) - ts).total_seconds() / 60.0
    return CoverageOut(
        n_states=stats["n_states"],
        n_cities=stats["n_cities"],
        n_stations=stats["n_stations"],
        n_records=stats["n_records"],
        pollutants=stats["pollutants"],
        states=state_list(db),
        latest_timestamp=stats["latest_timestamp"],
        data_age_minutes=round(age_min, 2) if age_min is not None else None,
        stale=bool(age_min is not None and age_min > 120),
    )


# ---------------------------------------------------------------------------
# Reference lists
# ---------------------------------------------------------------------------
@router.get("/states", response_model=List[str], tags=["Reference"])
def states(db: Session = Depends(get_db)):
    _load_once(db)
    return state_list(db)


@router.get("/cities", response_model=List[str], tags=["Reference"])
def cities(db: Session = Depends(get_db), state: Optional[str] = Query(None)):
    _load_once(db)
    return city_list(db, state)


@router.get("/stations", response_model=List[StationOut], tags=["Reference"])
def stations(db: Session = Depends(get_db),
             state: Optional[str] = Query(None),
             city: Optional[str] = Query(None)):
    _load_once(db)
    q = db.query(MonitoringStation)
    if state:
        q = q.filter(MonitoringStation.state == state)
    if city:
        q = q.filter(MonitoringStation.city == city)
    return q.order_by(MonitoringStation.state, MonitoringStation.city).all()


@router.get("/pollutants", response_model=List[str], tags=["Reference"])
def pollutants(db: Session = Depends(get_db)):
    _load_once(db)
    return sorted([r[0] for r in db.query(AirQualityObservation.pollutant).distinct().all()
                   if r[0]])


# ---------------------------------------------------------------------------
# Air quality observations
# ---------------------------------------------------------------------------
@router.get("/air-quality/latest", response_model=ObservationPage, tags=["Air Quality"])
def air_quality_latest(
    db: Session = Depends(get_db),
    state: Optional[str] = Query(None),
    city: Optional[str] = Query(None),
    station: Optional[str] = Query(None),
    pollutant: Optional[str] = Query(None),
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    _load_once(db)
    q = _apply_filters(
        db.query(AirQualityObservation), state, city, station, pollutant)
    total = q.count()
    rows = q.order_by(AirQualityObservation.timestamp.desc()).offset(offset).limit(limit).all()
    return ObservationPage(total=total, offset=offset, limit=limit, records=rows)


@router.get("/air-quality/historical", response_model=ObservationPage, tags=["Air Quality"])
def air_quality_historical(
    db: Session = Depends(get_db),
    state: Optional[str] = Query(None),
    city: Optional[str] = Query(None),
    station: Optional[str] = Query(None),
    pollutant: Optional[str] = Query(None),
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    _load_once(db)
    q = _apply_filters(
        db.query(AirQualityObservation), state, city, station, pollutant,
        from_date, to_date)
    total = q.count()
    rows = q.order_by(AirQualityObservation.timestamp.desc()).offset(offset).limit(limit).all()
    return ObservationPage(total=total, offset=offset, limit=limit, records=rows)


@router.get("/air-quality/state/{state_name}", response_model=ObservationPage,
            tags=["Air Quality"])
def air_quality_state(state_name: str, db: Session = Depends(get_db)):
    _load_once(db)
    rows = db.query(AirQualityObservation).filter(
        AirQualityObservation.state == state_name).all()
    if not rows:
        raise HTTPException(status_code=404, detail=f"No data for state {state_name}")
    return ObservationPage(total=len(rows), offset=0, limit=len(rows), records=rows)


@router.get("/air-quality/city/{city_name}", response_model=ObservationPage,
            tags=["Air Quality"])
def air_quality_city(city_name: str, db: Session = Depends(get_db),
                     state: Optional[str] = Query(None)):
    _load_once(db)
    q = db.query(AirQualityObservation).filter(
        AirQualityObservation.city == city_name)
    if state:
        q = q.filter(AirQualityObservation.state == state)
    rows = q.all()
    if not rows:
        raise HTTPException(status_code=404, detail=f"No data for city {city_name}")
    return ObservationPage(total=len(rows), offset=0, limit=len(rows), records=rows)


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------
@router.get("/analytics/national", tags=["Analytics"])
def analytics_national(db: Session = Depends(get_db)):
    _load_once(db)
    return national_stats(db)


@router.get("/analytics/state", response_model=List[StateOverviewOut], tags=["Analytics"])
def analytics_state(db: Session = Depends(get_db)):
    _load_once(db)
    return state_overview(db)


@router.get("/analytics/state/{state_name}", response_model=StateDetailOut,
            tags=["Analytics"])
def analytics_state_detail(state_name: str, db: Session = Depends(get_db)):
    _load_once(db)
    detail = state_detail(db, state_name)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"No data for state {state_name}")
    return detail


@router.get("/analytics/city", tags=["Analytics"])
def analytics_city(db: Session = Depends(get_db), state: Optional[str] = Query(None)):
    _load_once(db)
    q = db.query(AirQualityObservation)
    if state:
        q = q.filter(AirQualityObservation.state == state)
    cities = {}
    for r in q.all():
        key = (r.state, r.city)
        entry = cities.setdefault(
            key, {"state": r.state, "city": r.city,
                  "n_stations": set(), "n_records": 0})
        entry["n_stations"].add(r.station_name)
        entry["n_records"] += 1
    return [
        {"state": st, "city": ct,
         "n_stations": len(v["n_stations"]), "n_records": v["n_records"]}
        for (st, ct), v in cities.items()
    ]


@router.get("/analytics/city/{city_name}", response_model=CityDetailOut,
            tags=["Analytics"])
def analytics_city_detail(city_name: str, db: Session = Depends(get_db),
                          state: Optional[str] = Query(None)):
    _load_once(db)
    detail = city_detail(db, city_name, state)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"No data for city {city_name}")
    return detail


@router.get("/analytics/trends", tags=["Analytics"])
def analytics_trends(db: Session = Depends(get_db),
                     pollutant: Optional[str] = Query(None),
                     state: Optional[str] = Query(None)):
    _load_once(db)
    q = db.query(AirQualityObservation.timestamp,
                 func.avg(AirQualityObservation.pollutant_value))
    if pollutant:
        q = q.filter(AirQualityObservation.pollutant == pollutant)
    if state:
        q = q.filter(AirQualityObservation.state == state)
    q = q.filter(AirQualityObservation.pollutant_value.isnot(None))
    q = q.group_by(AirQualityObservation.timestamp).order_by(
        AirQualityObservation.timestamp)
    rows = q.all()
    return [{"timestamp": str(r[0]), "avg_value": round(r[1], 2)} for r in rows]


@router.get("/analytics/pollutants", response_model=List[PollutantStatOut],
            tags=["Analytics"])
def analytics_pollutants(db: Session = Depends(get_db)):
    _load_once(db)
    return all_pollutant_stats(db)


@router.get("/pollutants/{pollutant}/stats", response_model=PollutantStatOut,
            tags=["Analytics"])
def pollutant_stats_endpoint(pollutant: str, db: Session = Depends(get_db),
                             state: Optional[str] = Query(None),
                             city: Optional[str] = Query(None)):
    _load_once(db)
    stats = pollutant_stats(db, pollutant, state, city)
    if stats is None:
        raise HTTPException(
            status_code=404, detail=f"No data for pollutant {pollutant}")
    return stats


# ---------------------------------------------------------------------------
# AQI
# ---------------------------------------------------------------------------
@router.get("/aqi/categories", response_model=List[AQICategoryOut], tags=["AQI"])
def aqi_categories():
    return [AQICategoryOut(aqi_range=f"{low}-{high}", category=cat)
            for low, high, cat in AQI_CATEGORIES]


@router.get("/aqi/stations", response_model=List[StationAQIOut], tags=["AQI"])
def aqi_stations(db: Session = Depends(get_db),
                 state: Optional[str] = Query(None),
                 city: Optional[str] = Query(None),
                 limit: int = Query(1000, ge=1, le=5000)):
    _load_once(db)
    return station_aqi_summary(db, state, city, limit)


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------
@router.get("/data/export", tags=["Data"])
def data_export(db: Session = Depends(get_db),
                state: Optional[str] = Query(None),
                city: Optional[str] = Query(None),
                pollutant: Optional[str] = Query(None),
                from_date: Optional[str] = Query(None),
                to_date: Optional[str] = Query(None),
                limit: Optional[int] = Query(None, ge=1),
                format: str = Query("json", pattern="^(json|csv)$")):
    _load_once(db)
    q = _apply_filters(
        db.query(AirQualityObservation), state, city, None, pollutant,
        from_date, to_date)
    rows = q.order_by(AirQualityObservation.timestamp.desc()).all()
    if limit:
        rows = rows[:limit]
    if not rows:
        raise HTTPException(status_code=404, detail="No records match the filters")

    columns = [c.name for c in AirQualityObservation.__table__.columns]
    if format == "csv":
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=columns)
        writer.writeheader()
        for r in rows:
            writer.writerow({c: getattr(r, c) for c in columns})
        return Response(
            content="\ufeff" + buffer.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition":
                     'attachment; filename="air_quality_export.csv"'},
        )

    return {"count": len(rows),
            "records": [{c: getattr(r, c) for c in columns} for r in rows]}


@router.get("/data/quality", tags=["Data"])
def data_quality():
    if not VALIDATION_REPORT.exists():
        raise HTTPException(status_code=404, detail="Validation report not found")
    try:
        with open(VALIDATION_REPORT, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=500,
                            detail=f"Could not read validation report: {exc}")
