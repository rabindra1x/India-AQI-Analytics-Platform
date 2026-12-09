"""
api/v1/live_aqi.py
==================
REST endpoints for the near-real-time (live) AQI tracker.

All responses describe official CPCB observations retrieved through the
documented data.gov.in resource. When the provider is unavailable the API
returns stored observations with their real timestamps and an explicit
freshness status; it never invents values.

Route prefix: ``/api/v1/live`` (see ``app/main.py``).
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.database.session import get_db, init_db
from app.services.air_quality_ingestion import (
    cooldown_remaining_seconds,
    run_ingestion_cycle,
    scheduler_info,
)
from app.services.live_aqi_service import (
    _iso,
    bootstrap_snapshots_from_observations,
    get_area,
    get_history,
    get_pollutants,
    get_station_detail,
    get_status,
    list_cities,
    list_locations,
    list_states,
    list_stations,
    nearest_stations,
    source_info,
    utcnow_naive,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/live", tags=["Live AQI"])

_NO_STORE = {"Cache-Control": "no-store, max-age=0"}


def _ensure_live_ready(db: Session) -> None:
    """Make the live module usable even without the FastAPI lifespan hook.

    Tables are created idempotently. If no live snapshots exist yet but stored
    observations do, snapshots are bootstrapped from those official readings.
    No data is fabricated: every value comes from an existing observation.
    """
    init_db()
    # ``bootstrap_snapshots_from_observations`` is a no-op when the stored
    # snapshots were produced by the current methodology; it rebuilds them when
    # the snapshot version changed and there are observations to rebuild from.
    bootstrap_snapshots_from_observations(db)


# ---------------------------------------------------------------------------
# Availability / discovery
# ---------------------------------------------------------------------------


@router.get("/status", summary="Live source and ingestion status")
def live_status(
    response: Response,
    db: Session = Depends(get_db),
):
    _ensure_live_ready(db)
    response.headers.update(_NO_STORE)
    return get_status(db, scheduler_info=scheduler_info())


@router.get("/locations", summary="States and cities with monitoring coverage")
def live_locations(
    response: Response,
    query: Optional[str] = Query(None, description="Filter by state or city name"),
    db: Session = Depends(get_db),
):
    _ensure_live_ready(db)
    response.headers.update(_NO_STORE)
    return list_locations(db, query=query)


@router.get("/states", summary="States with reported monitoring stations")
def live_states(
    response: Response,
    query: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    _ensure_live_ready(db)
    response.headers.update(_NO_STORE)
    states = list_states(db, query=query)
    return {
        "count": len(states),
        "states": states,
        "source": source_info(),
    }


@router.get("/cities", summary="Cities with reported monitoring stations")
def live_cities(
    response: Response,
    state: Optional[str] = Query(None),
    query: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    _ensure_live_ready(db)
    response.headers.update(_NO_STORE)
    cities = list_cities(db, state=state, query=query)
    return {
        "count": len(cities),
        "cities": cities,
        "scope": {"state": state, "query": query},
        "note": (
            "A city appears only when at least one monitoring station in it has "
            "reported. Not every city has a functioning station."
        ),
    }


# ---------------------------------------------------------------------------
# Stations and AQI
# ---------------------------------------------------------------------------


@router.get("/stations", summary="Monitoring stations with latest readings")
def live_stations(
    response: Response,
    state: Optional[str] = Query(None),
    city: Optional[str] = Query(None),
    query: Optional[str] = Query(None, description="Free-text station search"),
    only_current: bool = Query(
        False, description="Only stations inside the configured freshness window"
    ),
    compact: bool = Query(True, description="Compact station cards"),
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    _ensure_live_ready(db)
    response.headers.update(_NO_STORE)
    return list_stations(
        db,
        state=state,
        city=city,
        query=query,
        only_current=only_current,
        compact=compact,
        offset=offset,
        limit=limit,
    )


@router.get("/aqi", summary="Latest AQI for an area or the whole country")
def live_aqi(
    response: Response,
    state: Optional[str] = Query(None),
    city: Optional[str] = Query(None),
    query: Optional[str] = Query(None),
    limit: int = Query(200, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    """Return per-station AQI results for the requested area.

    Deliberately does **not** average stations into a city or state AQI. A
    single station does not represent an entire city.
    """
    _ensure_live_ready(db)
    response.headers.update(_NO_STORE)

    if query:
        data = list_stations(db, query=query, compact=False, limit=limit)
        return {
            "scope": "search",
            "state": None,
            "city": None,
            "query": query,
            "total": data["total"],
            "stations": data["stations"],
            "aggregation": "none",
            "note": data["note"],
            "source": source_info(),
            "generated_at": _iso(utcnow_naive()),
        }

    return get_area(db, state=state, city=city, limit=limit)


@router.get("/station/{station_id}", summary="One station with readings and nearby stations")
def live_station_detail(
    station_id: str,
    response: Response,
    db: Session = Depends(get_db),
):
    _ensure_live_ready(db)
    response.headers.update(_NO_STORE)
    detail = get_station_detail(db, station_id)
    if detail is None:
        raise HTTPException(
            status_code=404,
            detail=(
                f"No monitoring station matches '{station_id}'. "
                "Use /api/v1/live/stations to search available stations."
            ),
        )
    return detail


@router.get("/nearest-station", summary="Nearest station to coordinates")
def live_nearest_station(
    response: Response,
    lat: float = Query(..., ge=-90, le=90, description="Browser latitude (WGS84)"),
    lon: float = Query(..., ge=-180, le=180, description="Browser longitude (WGS84)"),
    radius_km: float = Query(100.0, ge=1, le=500),
    limit: int = Query(8, ge=1, le=50),
    db: Session = Depends(get_db),
):
    """Return the nearest monitoring stations to the supplied coordinates.

    Coordinates are used only for this request and are not stored. The
    response always distinguishes the truly nearest station from the nearest
    station that has recent valid data.
    """
    _ensure_live_ready(db)
    response.headers.update(_NO_STORE)
    return nearest_stations(db, lat, lon, radius_km=radius_km, limit=limit)


# ---------------------------------------------------------------------------
# Pollutants and history
# ---------------------------------------------------------------------------


@router.get("/pollutants", summary="Pollutant metadata and coverage")
def live_pollutants(
    response: Response,
    db: Session = Depends(get_db),
):
    _ensure_live_ready(db)
    response.headers.update(_NO_STORE)
    return get_pollutants(db)


@router.get("/history", summary="Stored observation history for a station")
def live_history(
    response: Response,
    station_id: str = Query(..., description="Station id or exact station name"),
    pollutant: Optional[str] = Query(None),
    hours: int = Query(72, ge=1, le=720),
    limit: int = Query(1000, ge=1, le=5000),
    db: Session = Depends(get_db),
):
    _ensure_live_ready(db)
    response.headers.update(_NO_STORE)
    history = get_history(
        db, station_id, pollutant=pollutant, hours=hours, limit=limit
    )
    if history is None:
        raise HTTPException(
            status_code=404,
            detail=f"No monitoring station matches '{station_id}'.",
        )
    return history


# ---------------------------------------------------------------------------
# Manual refresh
# ---------------------------------------------------------------------------


@router.post("/refresh", summary="Trigger a provider retrieval now")
async def live_refresh(
    response: Response,
    force: bool = Query(
        False,
        description="Ignore the request cooldown (use sparingly; the provider "
        "rate-limits requests)",
    ),
):
    """Run one ingestion cycle on demand.

    This re-reads the provider snapshot. It does **not** create a new
    monitoring-station observation; the station's own observation timestamp is
    returned and must be displayed.
    """
    response.headers.update(_NO_STORE)

    remaining = cooldown_remaining_seconds()
    if remaining > 0 and not force:
        return {
            "refreshed": False,
            "status": "cooldown",
            "cooldown_remaining_seconds": remaining,
            "message": (
                "A retrieval ran recently. The provider publishes roughly "
                "hourly snapshots, so refreshing more often does not produce "
                "new station observations."
            ),
        }

    summary = await asyncio.to_thread(run_ingestion_cycle, "manual")
    status = summary.get("status")
    return {
        "refreshed": status == "success",
        "status": status,
        "summary": summary,
        "message": (
            "Provider snapshot retrieved and stored."
            if status == "success"
            else summary.get("error")
            or "The provider snapshot could not be retrieved. Stored "
            "observations remain available with their real timestamps."
        ),
    }
