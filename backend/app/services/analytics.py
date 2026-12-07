"""
services/analytics.py
=====================
Statistical aggregations over the observations table.
"""

from collections import defaultdict
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.air_quality import AirQualityObservation
from app.services.aqi import sub_index, category_for_aqi

# Canonical units used by the CPCB feed.
UNIT_BY_POLLUTANT = {
    "PM2.5": "µg/m³",
    "PM10": "µg/m³",
    "NO2": "µg/m³",
    "SO2": "µg/m³",
    # The data.gov.in feed does not declare a CO unit, so it is not asserted.
    "CO": "unconfirmed",
    "O3": "µg/m³",
    "NH3": "µg/m³",
    "Pb": "µg/m³",
}

def _describe(values: List[float]) -> Dict[str, Optional[float]]:
    """Mean/median/min/max/std for a list of finite floats."""
    vals = sorted(v for v in values if v is not None and v == v)  # drop NaN
    n = len(vals)
    if n == 0:
        return {"mean": None, "median": None, "min": None, "max": None, "std": None}
    mean = sum(vals) / n
    median = (vals[n // 2] if n % 2 else (vals[n // 2 - 1] + vals[n // 2]) / 2)
    variance = sum((x - mean) ** 2 for x in vals) / n
    return {
        "mean": round(mean, 2),
        "median": round(median, 2),
        "min": round(min(vals), 2),
        "max": round(max(vals), 2),
        "std": round(variance ** 0.5, 2),
    }


def pollutant_stats(db: Session, pollutant: str,
                    state: Optional[str] = None,
                    city: Optional[str] = None) -> Optional[dict]:
    """Return statistics for one pollutant, or ``None`` if there are no rows."""
    q = db.query(AirQualityObservation).filter(
        AirQualityObservation.pollutant == pollutant,
    )
    if state:
        q = q.filter(AirQualityObservation.state == state)
    if city:
        q = q.filter(AirQualityObservation.city == city)
    rows = q.all()
    if not rows:
        return None

    values = [r.pollutant_value for r in rows
              if r.pollutant_value is not None and r.pollutant_value == r.pollutant_value]
    unit = next((r.unit for r in rows if r.unit), UNIT_BY_POLLUTANT.get(pollutant, ""))
    stats = _describe(values)
    return {
        "pollutant": pollutant,
        "unit": unit,
        "n_records": len(rows),
        "n_valid": len(values),
        **stats,
    }


def all_pollutant_stats(db: Session) -> List[dict]:
    """Statistics for every pollutant present in the database."""
    pollutants = sorted(
        r[0] for r in db.query(AirQualityObservation.pollutant).distinct().all()
        if r[0]
    )
    out = []
    for pollutant in pollutants:
        stats = pollutant_stats(db, pollutant)
        if stats is not None:
            out.append(stats)
    return out


def national_stats(db: Session):
    total = db.query(AirQualityObservation).count()
    states = db.query(AirQualityObservation.state).distinct().count()
    cities = db.query(AirQualityObservation.city).distinct().count()
    stations = db.query(AirQualityObservation.station_name).distinct().count()
    pollutants = [r[0] for r in db.query(AirQualityObservation.pollutant).distinct().all()]
    latest = db.query(AirQualityObservation.timestamp).order_by(
        AirQualityObservation.timestamp.desc()).first()
    return {
        "n_records": total,
        "n_states": states,
        "n_cities": cities,
        "n_stations": stations,
        "pollutants": pollutants,
        "latest_timestamp": str(latest[0]) if latest else None,
    }


def state_list(db: Session):
    rows = db.query(AirQualityObservation.state).distinct().all()
    return sorted([r[0] for r in rows if r[0]])


def city_list(db: Session, state: Optional[str] = None):
    q = db.query(AirQualityObservation.city).distinct()
    if state:
        q = q.filter(AirQualityObservation.state == state)
    return sorted([r[0] for r in q.all() if r[0]])


def station_list(db: Session, state: Optional[str] = None,
                 city: Optional[str] = None):
    q = db.query(AirQualityObservation.station_name,
                 AirQualityObservation.state,
                 AirQualityObservation.city).distinct()
    if state:
        q = q.filter(AirQualityObservation.state == state)
    if city:
        q = q.filter(AirQualityObservation.city == city)
    return [{"station": r[0], "state": r[1], "city": r[2]} for r in q.all()]


def _pollutant_breakdown(rows) -> List[dict]:
    """Per-pollutant stats for a collection of observation rows."""
    grouped = defaultdict(list)
    units = {}
    for r in rows:
        grouped[r.pollutant].append(r.pollutant_value)
        if r.unit and r.pollutant not in units:
            units[r.pollutant] = r.unit

    out = []
    for pollutant in sorted(grouped):
        values = [v for v in grouped[pollutant] if v is not None and v == v]
        stats = _describe(values)
        out.append({
            "pollutant": pollutant,
            "unit": units.get(pollutant, UNIT_BY_POLLUTANT.get(pollutant, "")),
            "n_records": len(grouped[pollutant]),
            "n_valid": len(values),
            **stats,
        })
    return out


def state_overview(db: Session) -> List[dict]:
    """One summary row per state, including average PM2.5 / PM10."""
    rows = db.query(AirQualityObservation).all()
    grouped = defaultdict(list)
    for r in rows:
        grouped[r.state].append(r)

    out = []
    for state, items in grouped.items():
        stations = {r.station_name for r in items}
        cities = {r.city for r in items}
        pm25 = [r.pollutant_value for r in items
                if r.pollutant == "PM2.5" and r.pollutant_value is not None
                and r.pollutant_value == r.pollutant_value]
        pm10 = [r.pollutant_value for r in items
                if r.pollutant == "PM10" and r.pollutant_value is not None
                and r.pollutant_value == r.pollutant_value]
        out.append({
            "state": state,
            "n_stations": len(stations),
            "n_cities": len(cities),
            "n_records": len(items),
            "pm25_avg": round(sum(pm25) / len(pm25), 2) if pm25 else None,
            "pm10_avg": round(sum(pm10) / len(pm10), 2) if pm10 else None,
        })
    out.sort(key=lambda x: x["state"] or "")
    return out


def state_detail(db: Session, state_name: str) -> Optional[dict]:
    rows = db.query(AirQualityObservation).filter(
        AirQualityObservation.state == state_name).all()
    if not rows:
        return None
    return {
        "state": state_name,
        "n_stations": len({r.station_name for r in rows}),
        "n_cities": len({r.city for r in rows}),
        "n_records": len(rows),
        "pollutants": _pollutant_breakdown(rows),
    }


def station_aqi_summary(db: Session, state: Optional[str] = None,
                        city: Optional[str] = None,
                        limit: int = 1000) -> List[dict]:
    """Per-station AQI summary computed from the latest observations.

    Uses the stored ``calculated_aqi`` when available, otherwise derives the
    worst valid sub-index directly from the pollutant concentrations.
    """
    q = db.query(AirQualityObservation)
    if state:
        q = q.filter(AirQualityObservation.state == state)
    if city:
        q = q.filter(AirQualityObservation.city == city)
    rows = q.all()

    grouped = defaultdict(list)
    for r in rows:
        grouped[(r.station_name, r.state, r.city)].append(r)

    out = []
    for (station_name, station_state, station_city), items in grouped.items():
        # Mirror the ETL: unusable readings are stored but never drive the AQI.
        valid_items = [r for r in items
                       if r.aqi_usable is None or bool(r.aqi_usable)]
        subindices = []
        values = {}
        for r in valid_items:
            si, cat = sub_index(r.pollutant, r.pollutant_value)
            if si is not None:
                subindices.append({
                    "pollutant": r.pollutant,
                    "value": si,
                    "concentration": r.pollutant_value,
                    "category": cat,
                })
                values[r.pollutant] = (si, cat)

        stored = next((r.calculated_aqi for r in items
                       if r.calculated_aqi is not None), None)
        stored_cat = next((r.aqi_category for r in items if r.aqi_category), None)
        if stored is not None:
            overall, overall_cat = stored, stored_cat or category_for_aqi(stored)
        elif values:
            overall, overall_cat = max(values.values(), key=lambda v: v[0])
        else:
            overall, overall_cat = None, None

        n_pollutants = len(values)
        first = items[0]
        out.append({
            "station": station_name,
            "station_id": first.station_id,
            "state": station_state,
            "city": station_city,
            "latitude": first.latitude,
            "longitude": first.longitude,
            "n_pollutants": n_pollutants,
            "subindices": subindices,
            "overall_aqi": round(float(overall), 2) if overall is not None else None,
            "overall_aqi_category": overall_cat,
            # Official CPCB AQI requires >=16 hours of data; a single
            # snapshot can never satisfy that, so this is always False. The
            # per-station pollutant count above still lets consumers judge
            # pollutant coverage.
            "aqi_data_sufficient": False,
        })

    out.sort(key=lambda x: (x["overall_aqi"] is None, -(x["overall_aqi"] or 0)))
    return out[:limit]


def city_detail(db: Session, city_name: str,
                state: Optional[str] = None) -> Optional[dict]:
    q = db.query(AirQualityObservation).filter(
        AirQualityObservation.city == city_name)
    if state:
        q = q.filter(AirQualityObservation.state == state)
    rows = q.all()
    if not rows:
        return None
    stations = []
    seen = set()
    for r in rows:
        if r.station_name not in seen:
            seen.add(r.station_name)
            stations.append({
                "station_name": r.station_name,
                "station_id": r.station_id,
                "latitude": r.latitude,
                "longitude": r.longitude,
            })
    return {
        "state": state or rows[0].state,
        "city": city_name,
        "n_stations": len(stations),
        "n_records": len(rows),
        "stations": stations,
        "pollutants": _pollutant_breakdown(rows),
    }
