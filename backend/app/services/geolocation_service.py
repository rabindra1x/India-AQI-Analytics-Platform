"""
services/geolocation_service.py
===============================
Geospatial helpers for the "Use my location" feature.

The user's browser coordinates are used only for the duration of the request
to rank monitoring stations by distance. They are not stored in the database
or written to logs.
"""

from __future__ import annotations

import math
from datetime import datetime, timedelta
from typing import Any, Dict, Iterable, List, Optional

from sqlalchemy.orm import Session

from app.models.live_aqi import LiveStationSnapshot

EARTH_RADIUS_KM = 6371.0088


def haversine_km(
    latitude_1: float,
    longitude_1: float,
    latitude_2: float,
    longitude_2: float,
) -> float:
    """Great-circle distance between two WGS84 points in kilometres."""
    lat1 = math.radians(float(latitude_1))
    lon1 = math.radians(float(longitude_1))
    lat2 = math.radians(float(latitude_2))
    lon2 = math.radians(float(longitude_2))

    d_lat = lat2 - lat1
    d_lon = lon2 - lon1
    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(d_lon / 2) ** 2
    )
    return 2 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))


def _is_valid_coordinate(latitude: Any, longitude: Any) -> bool:
    try:
        lat = float(latitude)
        lon = float(longitude)
    except (TypeError, ValueError):
        return False
    return -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0


def find_nearby_snapshots(
    db: Session,
    latitude: float,
    longitude: float,
    *,
    radius_km: float = 100.0,
    limit: int = 10,
    recent_cutoff: Optional[datetime] = None,
    include_stale: bool = True,
) -> List[Dict[str, Any]]:
    """Return station snapshots ordered by distance.

    Each item is ``{"snapshot": LiveStationSnapshot, "distance_km": float,
    "has_recent_data": bool}``.

    ``recent_cutoff`` is a naive UTC timestamp; a station is treated as
    having recent data when its observation time is at or after the cutoff and
    it has at least one valid pollutant reading.
    """
    query = db.query(LiveStationSnapshot).filter(
        LiveStationSnapshot.latitude.isnot(None),
        LiveStationSnapshot.longitude.isnot(None),
    )
    candidates = query.all()

    results: List[Dict[str, Any]] = []
    for snapshot in candidates:
        if not _is_valid_coordinate(snapshot.latitude, snapshot.longitude):
            continue
        distance = haversine_km(
            latitude,
            longitude,
            snapshot.latitude,
            snapshot.longitude,
        )
        if distance > radius_km:
            continue
        has_recent = bool(
            snapshot.observation_time
            and (recent_cutoff is None or snapshot.observation_time >= recent_cutoff)
            and (snapshot.n_valid_pollutants or 0) > 0
        )
        if not include_stale and not has_recent:
            continue
        results.append(
            {
                "snapshot": snapshot,
                "distance_km": round(distance, 2),
                "has_recent_data": has_recent,
            }
        )

    results.sort(key=lambda item: item["distance_km"])
    return results[: max(1, int(limit))]


def nearest_snapshot(
    db: Session,
    latitude: float,
    longitude: float,
    *,
    radius_km: float = 100.0,
    recent_cutoff: Optional[datetime] = None,
) -> Optional[Dict[str, Any]]:
    """Return the single nearest station, regardless of data freshness."""
    results = find_nearby_snapshots(
        db,
        latitude,
        longitude,
        radius_km=radius_km,
        limit=1,
        recent_cutoff=recent_cutoff,
        include_stale=True,
    )
    return results[0] if results else None


def nearest_with_recent_data(
    db: Session,
    latitude: float,
    longitude: float,
    *,
    radius_km: float = 100.0,
    recent_cutoff: Optional[datetime] = None,
) -> Optional[Dict[str, Any]]:
    """Return the nearest station with recent valid observations."""
    results = find_nearby_snapshots(
        db,
        latitude,
        longitude,
        radius_km=radius_km,
        limit=100,
        recent_cutoff=recent_cutoff,
        include_stale=False,
    )
    return results[0] if results else None


def expand_radius_until_found(
    db: Session,
    latitude: float,
    longitude: float,
    *,
    start_radius_km: float,
    max_radius_km: float,
    recent_cutoff: Optional[datetime] = None,
) -> Optional[Dict[str, Any]]:
    """Find the nearest recent station, expanding the search radius.

    This is useful for rural users whose closest reporting station may be
    outside the initial radius. The returned distance is always the true
    great-circle distance, never a fabricated proximity value.
    """
    radius = max(float(start_radius_km), 1.0)
    maximum = max(radius, float(max_radius_km))
    while radius <= maximum:
        found = nearest_with_recent_data(
            db,
            latitude,
            longitude,
            radius_km=radius,
            recent_cutoff=recent_cutoff,
        )
        if found is not None:
            return found
        radius *= 2
    return None


def previous_cutoff(hours: int) -> datetime:
    """Naive UTC cutoff used to decide whether a station has recent data."""
    return datetime.utcnow() - timedelta(hours=max(1, int(hours)))
