"""
services/live_aqi_service.py
============================
Near-real-time CPCB air-quality data service.

Responsibilities
----------------
* Retrieve the documented data.gov.in CPCB resource with retries, pagination
  and rate-limit handling.
* Normalise records (pollutant names, IST -> UTC timestamps, coordinates,
  units, quality flags, duplicate detection).
* Upsert stations and append observations to the historical store.
* Build a fast latest-snapshot cache per station and calculate CPCB
  sub-indices / AQI status.
* Serve the live API with explicit freshness and source metadata.

Credentials
-----------
The data.gov.in API key is read from ``DATA_GOV_IN_API_KEY`` on the backend
only. It is never included in API responses or frontend JavaScript.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import threading
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import requests
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import (
    AQI_BASE_URL,
    AQI_RESOURCE_ID,
    CPCB_CCR_DOCS_URL,
    CPCB_CCR_URL,
    DATA_GOV_IN_API_KEY,
    DATA_GOV_IN_RESOURCE_PAGE,
    LIVE_API_RETRY_ATTEMPTS,
    LIVE_API_RETRY_BACKOFF_SECONDS,
    LIVE_API_TIMEOUT_SECONDS,
    LIVE_CACHE_TTL_SECONDS,
    LIVE_CO_UNIT,
    LIVE_CO_UNIT_CONFIRMED,
    LIVE_DATASET_TITLE,
    LIVE_DELAYED_HOURS,
    LIVE_FRONTEND_REFRESH_SECONDS,
    LIVE_FRESH_MINUTES,
    LIVE_HISTORY_RETENTION_DAYS,
    LIVE_INGESTION_ENABLED,
    LIVE_INGESTION_INTERVAL_MINUTES,
    LIVE_MIN_24H_HOURS,
    LIVE_MIN_8H_HOURS,
    LIVE_NEAREST_MAX_RADIUS_KM,
    LIVE_NEAREST_RADIUS_KM,
    LIVE_PAGE_DELAY_SEC,
    LIVE_PAGE_LIMIT,
    LIVE_RECENT_HOURS,
    LIVE_REQUEST_COOLDOWN_SECONDS,
    LIVE_SOURCE_AVG_IS_REQUIRED_PERIOD,
    LIVE_SOURCE_LICENSE,
    LIVE_SOURCE_NAME,
    LIVE_STALE_HOURS,
)
from app.models.air_quality import AirQualityObservation, MonitoringStation
from app.models.live_aqi import LiveIngestionState, LiveStationSnapshot
from app.services.aqi_calculator import (
    AQI_MAX,
    AVERAGING_HOURS,
    BREAKPOINTS,
    PHYSICAL_MAX,
    POLLUTANT_NAMES,
    POLLUTANT_UNITS,
    PRIMARY_POLLUTANTS,
    calculate_station_aqi,
    category_for_aqi,
    compute_sub_index,
)
from app.services.geolocation_service import (
    find_nearby_snapshots,
    haversine_km,
)

logger = logging.getLogger(__name__)

IST_OFFSET = timedelta(hours=5, minutes=30)

POLLUTANT_SOURCE_MAP = {
    "PM2.5": "PM2.5",
    "PM25": "PM2.5",
    "PM10": "PM10",
    "NO2": "NO2",
    "SO2": "SO2",
    "CO": "CO",
    "OZONE": "O3",
    "O3": "O3",
    "NH3": "NH3",
    "PB": "Pb",
    "Pb": "Pb",
}

QUALITY_VALID = "VALID"
QUALITY_FLAGGED = "FLAGGED"

# Bump this whenever snapshot computation changes (AQI rules, units, field
# shape). Stored snapshots with a different version are recomputed from the
# stored observations on startup so the API never serves results produced by
# an older methodology.
SNAPSHOT_VERSION = 2


class LiveSourceError(RuntimeError):
    """Base class for provider retrieval failures."""


class LiveSourceNotConfigured(LiveSourceError):
    """The data.gov.in API key is not configured."""


class LiveSourceUnavailable(LiveSourceError):
    """The provider could not be reached or returned an invalid response."""


class LiveSourceRateLimited(LiveSourceError):
    """The provider rejected the request because of rate limiting."""


# ---------------------------------------------------------------------------
# Time and JSON helpers
# ---------------------------------------------------------------------------


def utcnow_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _to_naive_utc(value: Any) -> Optional[datetime]:
    if value is None:
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        text = str(value).strip()
        if not text:
            return None
        text = text.replace("Z", "+00:00")
        try:
            dt = datetime.fromisoformat(text)
        except (TypeError, ValueError):
            try:
                dt = datetime.strptime(text, "%d-%m-%Y %H:%M:%S")
                dt = dt - IST_OFFSET
            except (TypeError, ValueError):
                return None
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _parse_source_timestamp(value: Any) -> Optional[datetime]:
    """Parse the provider's ``last_update`` value.

    The documented data.gov.in feed uses ``DD-MM-YYYY HH:MM:SS`` in Indian
    Standard Time. ISO timestamps are accepted for robustness; a timestamp
    without an offset is treated as IST when it matches the documented format
    and UTC otherwise.
    """
    text = str(value or "").strip()
    if not text:
        return None

    for fmt in ("%d-%m-%Y %H:%M:%S", "%d-%m-%Y %H:%M"):
        try:
            parsed = datetime.strptime(text, fmt)
            return parsed - IST_OFFSET
        except ValueError:
            continue

    # ISO-like values
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is not None:
        return parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed


def _parse_provider_updated(value: Any) -> Optional[datetime]:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed


def _json_loads(value: Optional[str], default: Any) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return default


def _json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


def _iso(value: Optional[datetime]) -> Optional[str]:
    return value.isoformat() if value else None


def _finite(value: Any) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def _station_id_for(name: str) -> str:
    """Return a stable station identifier compatible with the existing DB.

    Existing rows use the station name as ``station_id``. The column is 100
    characters wide in the analytical table, so unusually long names are
    replaced by a deterministic hash.
    """
    cleaned = str(name or "").strip()
    if len(cleaned) <= 100:
        return cleaned
    return "st-" + hashlib.sha1(cleaned.encode("utf-8")).hexdigest()[:24]


def _agency_from_name(station_name: str) -> Optional[str]:
    if " - " in station_name:
        suffix = station_name.rsplit(" - ", 1)[-1].strip()
        if 0 < len(suffix) <= 40:
            return suffix
    return None


# ---------------------------------------------------------------------------
# Source metadata
# ---------------------------------------------------------------------------


def source_info() -> Dict[str, Any]:
    return {
        "provider": "Central Pollution Control Board (CPCB) via data.gov.in",
        "dataset_title": LIVE_DATASET_TITLE,
        "resource_id": AQI_RESOURCE_ID,
        "source_url": AQI_BASE_URL,
        "resource_page_url": DATA_GOV_IN_RESOURCE_PAGE,
        "cpcb_url": CPCB_CCR_URL,
        "cpcb_docs_url": CPCB_CCR_DOCS_URL,
        "license": LIVE_SOURCE_LICENSE,
        "update_frequency": (
            "The provider publishes a latest station snapshot approximately "
            "hourly. The backend ingestion cycle is configurable and does not "
            "imply that every station produced a new observation."
        ),
        "api_key_configured": bool(DATA_GOV_IN_API_KEY),
        "official_aqi_in_feed": False,
        "notes": [
            "The documented data.gov.in resource contains pollutant min/max/avg "
            "values and last_update; it does not contain an official AQI field.",
            "Official AQI values are therefore only shown when a provider "
            "actually supplies one. Independently calculated values and "
            "indicative sub-indices are labelled separately.",
            "No undocumented CPCB endpoint is scraped.",
        ],
    }


# ---------------------------------------------------------------------------
# Provider retrieval
# ---------------------------------------------------------------------------


def _provider_error_message(response: requests.Response) -> str:
    try:
        body = response.json()
        if isinstance(body, dict):
            return str(body.get("error") or body.get("message") or body)
    except ValueError:
        pass
    return response.text[:300] if response.text else response.reason or "HTTP error"


def fetch_provider_snapshot() -> Dict[str, Any]:
    """Fetch all pages of the documented data.gov.in resource.

    Pagination uses ``offset``/``limit``; the documented maximum page size is
    1000. The method retries rate limits and transient failures with
    exponential backoff. API keys are never logged.
    """
    if not DATA_GOV_IN_API_KEY:
        raise LiveSourceNotConfigured(
            "DATA_GOV_IN_API_KEY is not configured on the backend. "
            "Register at https://data.gov.in/ and set the environment variable."
        )

    session = requests.Session()
    session.headers.update(
        {
            "Accept": "application/json",
            "User-Agent": "IndiaAQI-Live/1.0",
        }
    )

    records: List[Dict[str, Any]] = []
    offset = 0
    page = 0
    total: Optional[int] = None
    metadata: Dict[str, Any] = {}

    while True:
        page += 1
        params = {
            "api-key": DATA_GOV_IN_API_KEY,
            "format": "json",
            "offset": offset,
            "limit": LIVE_PAGE_LIMIT,
        }

        payload: Optional[Dict[str, Any]] = None
        last_error: Optional[str] = None

        for attempt in range(1, LIVE_API_RETRY_ATTEMPTS + 1):
            try:
                response = session.get(
                    AQI_BASE_URL,
                    params=params,
                    timeout=LIVE_API_TIMEOUT_SECONDS,
                )
            except requests.RequestException as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                wait = LIVE_API_RETRY_BACKOFF_SECONDS * attempt
                logger.warning(
                    "data.gov.in request failed (attempt %s/%s): %s; retrying in %.1fs",
                    attempt,
                    LIVE_API_RETRY_ATTEMPTS,
                    last_error,
                    wait,
                )
                time.sleep(wait)
                continue

            if response.status_code == 429:
                retry_after = response.headers.get("Retry-After")
                try:
                    wait = float(retry_after) if retry_after else (
                        LIVE_API_RETRY_BACKOFF_SECONDS * attempt
                    )
                except ValueError:
                    wait = LIVE_API_RETRY_BACKOFF_SECONDS * attempt
                wait = min(max(wait, 1.0), 120.0)
                last_error = "Rate limit exceeded"
                logger.warning(
                    "data.gov.in rate limit (attempt %s/%s); retrying in %.1fs",
                    attempt,
                    LIVE_API_RETRY_ATTEMPTS,
                    wait,
                )
                time.sleep(wait)
                continue

            if response.status_code in (400, 401, 403):
                detail = _provider_error_message(response)
                raise LiveSourceUnavailable(
                    f"Provider rejected the request (HTTP {response.status_code}): "
                    f"{detail}. Verify DATA_GOV_IN_API_KEY and the resource id."
                )

            if response.status_code >= 500:
                last_error = f"HTTP {response.status_code}"
                wait = LIVE_API_RETRY_BACKOFF_SECONDS * attempt
                logger.warning(
                    "data.gov.in server error (attempt %s/%s): %s; retrying in %.1fs",
                    attempt,
                    LIVE_API_RETRY_ATTEMPTS,
                    last_error,
                    wait,
                )
                time.sleep(wait)
                continue

            try:
                response.raise_for_status()
                body = response.json()
            except (requests.RequestException, ValueError) as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                wait = LIVE_API_RETRY_BACKOFF_SECONDS * attempt
                logger.warning(
                    "data.gov.in invalid response (attempt %s/%s): %s; retrying in %.1fs",
                    attempt,
                    LIVE_API_RETRY_ATTEMPTS,
                    last_error,
                    wait,
                )
                time.sleep(wait)
                continue

            if not isinstance(body, dict):
                last_error = "Provider returned a non-object JSON payload"
                continue

            payload = body
            break

        if payload is None:
            if last_error and "Rate limit" in last_error:
                raise LiveSourceRateLimited(
                    "data.gov.in is rate-limiting this deployment. "
                    "Check the API key quota and retry later."
                )
            raise LiveSourceUnavailable(
                f"Could not retrieve data.gov.in page {page}: {last_error or 'unknown error'}"
            )

        page_records = payload.get("records") or []
        if page == 1:
            total_raw = payload.get("total")
            try:
                total = int(total_raw) if total_raw is not None else None
            except (TypeError, ValueError):
                total = None
            metadata = {
                "index_name": payload.get("index_name"),
                "title": payload.get("title"),
                "org": payload.get("org"),
                "source": payload.get("source"),
                "version": payload.get("version"),
                "status": payload.get("status"),
                "updated_date": payload.get("updated_date"),
                "created_date": payload.get("created_date"),
                "total_records": total,
                "fetched_at": utcnow_naive().isoformat(),
            }

        if not page_records:
            break

        records.extend(page_records)
        offset += len(page_records)

        if total is not None and offset >= total:
            break
        if len(page_records) < LIVE_PAGE_LIMIT:
            # A short page means the provider has no more records.
            break

        if LIVE_PAGE_DELAY_SEC:
            time.sleep(LIVE_PAGE_DELAY_SEC)

    if not records:
        raise LiveSourceUnavailable("The provider returned no air-quality records.")

    metadata["retrieved_records"] = len(records)
    metadata["pages"] = page
    return {"records": records, "metadata": metadata}


# ---------------------------------------------------------------------------
# Normalisation and validation
# ---------------------------------------------------------------------------


def normalize_records(
    raw_records: Iterable[Dict[str, Any]],
    *,
    retrieval_time: Optional[datetime] = None,
    co_unit_confirmed: bool = LIVE_CO_UNIT_CONFIRMED,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Validate and normalise provider records.

    Returns ``(records, stats)``. Invalid timestamps and records without a
    station are counted and skipped because they cannot be stored as a
    time-stamped observation. Other quality problems are retained with flags,
    matching the project's "never silently delete" rule.
    """
    retrieval = retrieval_time or utcnow_naive()
    now = utcnow_naive()
    stats = {
        "raw_records": 0,
        "normalized_records": 0,
        "invalid_timestamp": 0,
        "missing_station": 0,
        "unknown_pollutant": 0,
        "missing_value": 0,
        "negative_value": 0,
        "outlier_value": 0,
        "invalid_coordinates": 0,
        "duplicates": 0,
        "co_unit_unconfirmed": 0,
    }

    deduped: Dict[Tuple[str, str, datetime], Dict[str, Any]] = {}

    for raw in raw_records:
        stats["raw_records"] += 1
        if not isinstance(raw, dict):
            continue

        station_name = str(raw.get("station") or raw.get("station_name") or "").strip()
        if not station_name:
            stats["missing_station"] += 1
            continue

        state = str(raw.get("state") or "Unknown").strip() or "Unknown"
        city = str(raw.get("city") or "Unknown").strip() or "Unknown"
        country = str(raw.get("country") or "India").strip() or "India"

        pollutant_raw = str(
            raw.get("pollutant_id") or raw.get("pollutant") or ""
        ).strip()
        pollutant = POLLUTANT_SOURCE_MAP.get(
            pollutant_raw.upper() if pollutant_raw.upper() in POLLUTANT_SOURCE_MAP else pollutant_raw,
            pollutant_raw,
        )
        # Preserve the original casing for Pb and standard names.
        if pollutant.upper() == "PB":
            pollutant = "Pb"
        elif pollutant.upper() == "PM2.5":
            pollutant = "PM2.5"
        elif pollutant.upper() == "PM10":
            pollutant = "PM10"
        elif pollutant.upper() == "NO2":
            pollutant = "NO2"
        elif pollutant.upper() == "SO2":
            pollutant = "SO2"
        elif pollutant.upper() == "CO":
            pollutant = "CO"
        elif pollutant.upper() == "O3":
            pollutant = "O3"
        elif pollutant.upper() == "NH3":
            pollutant = "NH3"

        observed_at = _parse_source_timestamp(
            raw.get("last_update") or raw.get("timestamp") or raw.get("observed_at")
        )
        if observed_at is None:
            stats["invalid_timestamp"] += 1
            continue
        # Reject implausible future timestamps (clock skew tolerance 2 hours)
        # and timestamps from before this project could reasonably have data.
        if observed_at > now + timedelta(hours=2):
            stats["invalid_timestamp"] += 1
            continue
        if observed_at < now - timedelta(days=370):
            stats["invalid_timestamp"] += 1
            continue

        latitude = _finite(raw.get("latitude"))
        longitude = _finite(raw.get("longitude"))
        coordinates_valid = (
            latitude is not None
            and longitude is not None
            and 6.0 <= latitude <= 38.0
            and 67.0 <= longitude <= 98.0
        )
        if not coordinates_valid:
            stats["invalid_coordinates"] += 1

        value = _finite(raw.get("avg_value", raw.get("pollutant_avg")))
        min_value = _finite(raw.get("min_value", raw.get("pollutant_min")))
        max_value = _finite(raw.get("max_value", raw.get("pollutant_max")))

        quality_notes: List[str] = []
        flags: List[str] = []
        aqi_usable = True

        known_pollutant = pollutant in BREAKPOINTS
        if not known_pollutant:
            stats["unknown_pollutant"] += 1
            flags.append("unknown_pollutant")
            quality_notes.append(f"Unknown pollutant '{pollutant_raw}'.")
            aqi_usable = False

        if value is None:
            stats["missing_value"] += 1
            flags.append("missing_value")
            quality_notes.append("Average concentration is missing.")
            aqi_usable = False
        elif value < 0:
            stats["negative_value"] += 1
            flags.append("negative_value")
            quality_notes.append("Negative concentration is not physically valid.")
            aqi_usable = False
        elif known_pollutant:
            hard_max = PHYSICAL_MAX.get(pollutant)
            if hard_max is not None and value > hard_max:
                stats["outlier_value"] += 1
                flags.append("outlier_value")
                quality_notes.append(
                    f"Concentration exceeds the physical plausibility limit "
                    f"({hard_max:g} {POLLUTANT_UNITS.get(pollutant, '')})."
                )
                aqi_usable = False

        if not coordinates_valid:
            flags.append("invalid_coordinates")
            quality_notes.append("Station coordinates are missing or outside India.")

        if pollutant == "CO" and not co_unit_confirmed:
            stats["co_unit_unconfirmed"] += 1
            flags.append("co_unit_unconfirmed")
            aqi_usable = False
            quality_notes.append(
                "CO is displayed but excluded from the AQI because the source "
                "does not declare its unit."
            )

        reported_aqi = _finite(
            raw.get("reported_aqi")
            or raw.get("air_quality_index")
            or raw.get("aqi")
            or raw.get("aqi_value")
        )
        if reported_aqi is not None and (reported_aqi < 0 or reported_aqi > AQI_MAX):
            reported_aqi = None

        unit = (
            LIVE_CO_UNIT
            if pollutant == "CO"
            else POLLUTANT_UNITS.get(pollutant, raw.get("unit") or "")
        )

        status = QUALITY_FLAGGED if flags else QUALITY_VALID
        record = {
            "country": country,
            "state": state,
            "city": city,
            "station_name": station_name,
            "station_id": _station_id_for(station_name),
            "source_station_name": station_name,
            "agency": _agency_from_name(station_name),
            "latitude": latitude if coordinates_valid else None,
            "longitude": longitude if coordinates_valid else None,
            "pollutant": pollutant,
            "pollutant_raw": pollutant_raw,
            "value": value,
            "min_value": min_value,
            "max_value": max_value,
            "unit": unit,
            "observed_at": observed_at,
            "last_update_raw": raw.get("last_update"),
            "reported_aqi": reported_aqi,
            "quality_status": status,
            "quality_flags": flags,
            "quality_note": "; ".join(quality_notes) if quality_notes else None,
            "aqi_usable": bool(aqi_usable),
            "retrieval_time": retrieval,
        }

        key = (record["station_id"], pollutant, observed_at)
        if key in deduped:
            stats["duplicates"] += 1
            # Keep the first occurrence, matching the existing ETL rule.
            continue
        deduped[key] = record
        stats["normalized_records"] += 1

    return list(deduped.values()), stats


# ---------------------------------------------------------------------------
# Ingestion state and freshness
# ---------------------------------------------------------------------------


def get_or_create_ingestion_state(db: Session) -> LiveIngestionState:
    state = db.get(LiveIngestionState, 1)
    if state is None:
        state = LiveIngestionState(
            id=1,
            status="idle",
            source_name=LIVE_SOURCE_NAME,
            source_url=AQI_BASE_URL,
        )
        db.add(state)
        db.flush()
    return state


def source_status(state: Optional[LiveIngestionState]) -> str:
    if not DATA_GOV_IN_API_KEY:
        return "not_configured"
    if not LIVE_INGESTION_ENABLED:
        return "disabled"
    if state is None:
        return "pending"
    if state.status == "running":
        return "refreshing"
    if state.status == "error":
        return "error"
    if state.status == "not_configured":
        return "not_configured"
    if state.last_success_at is not None:
        return "ok"
    return "pending"


def compute_freshness(
    observation_time: Optional[datetime],
    retrieval_time: Optional[datetime],
    *,
    state: Optional[LiveIngestionState] = None,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Classify data freshness without ever calling old data live."""
    current = now or utcnow_naive()
    status_code = source_status(state)

    if observation_time is None:
        return {
            "observation_time": None,
            "retrieval_time": _iso(retrieval_time),
            "age_minutes": None,
            "status": "no_data",
            "label": "Data unavailable",
            "is_live": False,
            "is_current": False,
            "source_status": status_code,
            "explanation": (
                "No observation time is available for this station. "
                "No synthetic value is shown."
            ),
        }

    age_minutes = max(0.0, (current - observation_time).total_seconds() / 60.0)

    if age_minutes <= LIVE_FRESH_MINUTES:
        status = "latest"
        label = "Latest available reading"
        is_live = True
        is_current = True
        explanation = (
            "The observation is inside the configured fresh window. It is the "
            "latest reading the provider has supplied, not a new measurement "
            "created by refreshing this page."
        )
    elif age_minutes <= LIVE_RECENT_HOURS * 60:
        status = "recent"
        label = "Updated recently"
        is_live = False
        is_current = True
        explanation = (
            "The observation is recent but older than the fresh window. "
            "Check the observation timestamp before treating it as current."
        )
    elif age_minutes <= LIVE_DELAYED_HOURS * 60:
        status = "delayed"
        label = "Delayed observation"
        is_live = False
        is_current = False
        explanation = (
            "The observation is delayed. It is shown for context but is not a "
            "live reading."
        )
    elif age_minutes <= LIVE_STALE_HOURS * 60:
        status = "stale"
        label = "Stale data"
        is_live = False
        is_current = False
        explanation = (
            "The observation is stale. It must not be described as live."
        )
    else:
        status = "unavailable"
        label = "Data unavailable"
        is_live = False
        is_current = False
        explanation = (
            "No current monitoring data is available. The last stored "
            "observation is shown only for historical context."
        )

    return {
        "observation_time": _iso(observation_time),
        "retrieval_time": _iso(retrieval_time),
        "age_minutes": round(age_minutes, 2),
        "status": status,
        "label": label,
        "is_live": bool(is_live),
        "is_current": bool(is_current),
        "source_status": status_code,
        "explanation": explanation,
    }


# ---------------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------------


def upsert_stations(db: Session, records: Sequence[Dict[str, Any]]) -> int:
    """Create/update the monitoring-station registry."""
    grouped: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for record in records:
        grouped[record["station_id"]].append(record)

    existing = {
        row[0]: row[1]
        for row in db.query(MonitoringStation.station_id, MonitoringStation).all()
    }
    touched = 0
    for station_id, items in grouped.items():
        first = items[0]
        pollutants = {item["pollutant"] for item in items}
        latest = max(items, key=lambda item: item["observed_at"])
        station = existing.get(station_id)
        if station is None:
            station = MonitoringStation(
                station_id=station_id,
                station_name=first["station_name"],
                state=first["state"],
                city=first["city"],
                latitude=first["latitude"],
                longitude=first["longitude"],
                agency=first.get("agency"),
                n_pollutants_reported=len(pollutants),
                last_update=latest.get("last_update_raw"),
            )
            db.add(station)
            existing[station_id] = station
        else:
            station.station_name = first["station_name"]
            station.state = first["state"]
            station.city = first["city"]
            if first["latitude"] is not None:
                station.latitude = first["latitude"]
            if first["longitude"] is not None:
                station.longitude = first["longitude"]
            station.agency = first.get("agency") or station.agency
            station.n_pollutants_reported = len(pollutants)
            station.last_update = latest.get("last_update_raw")
        touched += 1
    db.flush()
    return touched


def insert_observations(
    db: Session,
    records: Sequence[Dict[str, Any]],
    *,
    retrieval_time: datetime,
) -> Dict[str, int]:
    """Append new observations, detecting duplicates by station/pollutant/time."""
    if not records:
        return {"inserted": 0, "duplicates": 0}

    timestamps = {record["observed_at"] for record in records}
    existing_keys: set[Tuple[str, str, datetime]] = set()
    if timestamps:
        # Query by the timestamp range instead of an IN list: a provider
        # snapshot can contain thousands of distinct timestamps and SQLite has
        # a limit on bound parameters.
        earliest = min(timestamps)
        latest = max(timestamps)
        existing_keys = {
            (row[0], row[1], row[2])
            for row in db.query(
                AirQualityObservation.station_id,
                AirQualityObservation.pollutant,
                AirQualityObservation.timestamp,
            )
            .filter(
                AirQualityObservation.timestamp >= earliest,
                AirQualityObservation.timestamp <= latest,
            )
            .all()
        }

    inserted = 0
    duplicates = 0
    seen: set[Tuple[str, str, datetime]] = set()

    for record in records:
        key = (record["station_id"], record["pollutant"], record["observed_at"])
        if key in existing_keys or key in seen:
            duplicates += 1
            continue
        seen.add(key)

        digest = hashlib.sha1(
            f"{record['station_id']}|{record['pollutant']}|"
            f"{record['observed_at'].isoformat()}".encode("utf-8")
        ).hexdigest()
        observation_id = f"live-{digest[:32]}"

        db.add(
            AirQualityObservation(
                observation_id=observation_id,
                timestamp=record["observed_at"],
                country=record["country"],
                state=record["state"],
                city=record["city"],
                station_name=record["station_name"],
                station_id=record["station_id"],
                latitude=record["latitude"],
                longitude=record["longitude"],
                pollutant=record["pollutant"],
                pollutant_value=record["value"],
                unit=record["unit"],
                reported_aqi=record.get("reported_aqi"),
                calculated_aqi=None,
                aqi_category=None,
                data_quality_status=record["quality_status"],
                aqi_usable=record["aqi_usable"],
                data_source=LIVE_SOURCE_NAME,
                retrieval_timestamp=retrieval_time,
                subindices_json=None,
            )
        )
        inserted += 1

    db.flush()
    return {"inserted": inserted, "duplicates": duplicates}


def _load_history(
    db: Session,
    station_ids: Sequence[str],
    *,
    since: datetime,
    until: datetime,
) -> Dict[str, Dict[str, List[Dict[str, Any]]]]:
    """Load stored hourly observations for rolling averages.

    Returns ``{station_id: {pollutant: [{timestamp, value}, ...]}}``.
    """
    if not station_ids:
        return {}
    unique_ids = list(dict.fromkeys(station_ids))
    rows = []
    # Keep bound parameters under SQLite's limit even with a nationwide set of
    # stations.
    for start in range(0, len(unique_ids), 400):
        chunk = unique_ids[start : start + 400]
        rows.extend(
            db.query(
                AirQualityObservation.station_id,
                AirQualityObservation.pollutant,
                AirQualityObservation.timestamp,
                AirQualityObservation.pollutant_value,
                AirQualityObservation.aqi_usable,
            )
            .filter(
                AirQualityObservation.station_id.in_(chunk),
                AirQualityObservation.timestamp >= since,
                AirQualityObservation.timestamp <= until,
                AirQualityObservation.pollutant_value.isnot(None),
            )
            .order_by(AirQualityObservation.timestamp.asc())
            .all()
        )

    history: Dict[str, Dict[str, List[Dict[str, Any]]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for station_id, pollutant, timestamp, value, usable in rows:
        if usable is False:
            continue
        history[station_id][pollutant].append(
            {"timestamp": timestamp, "value": value}
        )
    return history


def _snapshot_from_group(
    db: Session,
    station_id: str,
    items: Sequence[Dict[str, Any]],
    history: Dict[str, Dict[str, List[Dict[str, Any]]]],
    *,
    retrieval_time: datetime,
    source_name: str = LIVE_SOURCE_NAME,
    source_url: str = AQI_BASE_URL,
) -> Dict[str, Any]:
    """Build and persist one station snapshot, returning the ORM object."""
    latest_by_pollutant: Dict[str, Dict[str, Any]] = {}
    for item in items:
        existing = latest_by_pollutant.get(item["pollutant"])
        if existing is None or item["observed_at"] > existing["observed_at"]:
            latest_by_pollutant[item["pollutant"]] = item

    readings: List[Dict[str, Any]] = []
    reported_aqis: List[float] = []
    for pollutant, item in latest_by_pollutant.items():
        readings.append(
            {
                "pollutant": pollutant,
                "value": item["value"],
                "min_value": item.get("min_value"),
                "max_value": item.get("max_value"),
                "unit": item["unit"],
                "observed_at": item["observed_at"].isoformat(),
                "quality_note": item.get("quality_note"),
            }
        )
        if item.get("reported_aqi") is not None:
            reported_aqis.append(float(item["reported_aqi"]))

    first = items[0]
    reference_time = max(item["observed_at"] for item in items)
    station_history = history.get(station_id, {})
    result = calculate_station_aqi(
        readings,
        history=station_history,
        reference_time=reference_time,
        official_aqi=max(reported_aqis) if reported_aqis else None,
        co_unit_confirmed=LIVE_CO_UNIT_CONFIRMED,
        source_average_is_required_period=LIVE_SOURCE_AVG_IS_REQUIRED_PERIOD,
        min_24h_hours=LIVE_MIN_24H_HOURS,
        min_8h_hours=LIVE_MIN_8H_HOURS,
    )

    n_valid = result["sufficiency"]["n_valid_readings"]
    n_pollutants = len(readings)
    if n_valid == 0:
        quality_status = "NO_VALID_DATA"
    elif n_valid == n_pollutants:
        quality_status = QUALITY_VALID
    else:
        quality_status = QUALITY_FLAGGED

    quality = {
        "station_quality_status": quality_status,
        "raw_flags": sorted(
            {
                flag
                for item in items
                for flag in (item.get("quality_flags") or [])
            }
        ),
        "co_unit_confirmed": LIVE_CO_UNIT_CONFIRMED,
        "data_source_note": (
            "Raw pollutant readings are retained even when flagged; flagged "
            "readings do not drive the AQI."
        ),
    }

    snapshot = (
        db.query(LiveStationSnapshot)
        .filter(LiveStationSnapshot.station_id == station_id)
        .one_or_none()
    )
    if snapshot is None:
        snapshot = LiveStationSnapshot(station_id=station_id)
        db.add(snapshot)

    snapshot.station_name = first["station_name"]
    snapshot.state = first["state"]
    snapshot.city = first["city"]
    snapshot.latitude = first.get("latitude")
    snapshot.longitude = first.get("longitude")
    snapshot.agency = first.get("agency")
    snapshot.source_station_name = first.get("source_station_name") or first["station_name"]
    snapshot.observation_time = reference_time
    snapshot.retrieval_time = retrieval_time
    snapshot.source_name = source_name
    snapshot.source_url = source_url
    snapshot.source_license = LIVE_SOURCE_LICENSE
    snapshot.aqi_status = result["status"]
    snapshot.official_aqi = result["official_aqi"]
    snapshot.official_aqi_category = result["official_aqi_category"]
    snapshot.calculated_aqi = result["calculated_aqi"]
    snapshot.calculated_aqi_category = result["calculated_aqi_category"]
    snapshot.indicative_max_sub_index = result["indicative_max_sub_index"]
    snapshot.indicative_category = result["indicative_category"]
    snapshot.dominant_pollutant = result["dominant_pollutant"]
    snapshot.n_pollutants = n_pollutants
    snapshot.n_valid_pollutants = n_valid
    snapshot.data_quality_status = quality_status
    snapshot.pollutants_json = _json_dumps(result["readings"])
    snapshot.sub_indices_json = _json_dumps(result["sub_indices"])
    snapshot.sufficiency_json = _json_dumps(result["sufficiency"])
    methodology = dict(result["methodology"])
    methodology["snapshot_version"] = SNAPSHOT_VERSION
    snapshot.methodology_json = _json_dumps(methodology)
    snapshot.quality_json = _json_dumps(quality)
    snapshot.updated_at = utcnow_naive()
    db.flush()
    return snapshot


def prune_history(
    db: Session,
    *,
    retention_days: int = LIVE_HISTORY_RETENTION_DAYS,
    now: Optional[datetime] = None,
) -> int:
    """Delete live-ingested observations older than the retention window.

    ``retention_days <= 0`` keeps history indefinitely. Only rows created by
    this pipeline (``observation_id`` prefixed with ``live-``) are considered,
    so analytical rows loaded from the processed CSVs are never removed.
    """
    if retention_days <= 0:
        return 0
    cutoff = (now or utcnow_naive()) - timedelta(days=retention_days)
    deleted = (
        db.query(AirQualityObservation)
        .filter(
            AirQualityObservation.observation_id.like("live-%"),
            AirQualityObservation.timestamp < cutoff,
        )
        .delete(synchronize_session=False)
    )
    db.flush()
    return int(deleted or 0)


def rebuild_snapshots(
    db: Session,
    records: Sequence[Dict[str, Any]],
    *,
    retrieval_time: datetime,
) -> int:
    """Recompute the latest snapshot for every station in ``records``."""
    grouped: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for record in records:
        grouped[record["station_id"]].append(record)

    reference_time = max((r["observed_at"] for r in records), default=retrieval_time)
    since = reference_time - timedelta(hours=25)
    history = _load_history(
        db,
        list(grouped.keys()),
        since=since,
        until=reference_time + timedelta(minutes=5),
    )

    for station_id, items in grouped.items():
        _snapshot_from_group(
            db,
            station_id,
            items,
            history,
            retrieval_time=retrieval_time,
        )
    db.flush()
    return len(grouped)


def bootstrap_snapshots_from_observations(db: Session) -> int:
    """Build live snapshots from the existing stored observations.

    This makes the live module usable immediately on an existing deployment.
    It does not create data: every value comes from an already-stored official
    observation. The observation timestamps remain visible and stale data is
    labelled as stale.
    """
    existing = db.query(LiveStationSnapshot).count()
    if existing > 0:
        sample = db.query(LiveStationSnapshot).first()
        stored = _json_loads(sample.methodology_json, {}) if sample else {}
        if stored.get("snapshot_version") == SNAPSHOT_VERSION:
            return 0
        logger.info(
            "Rebuilding %s live snapshots computed by an older methodology",
            existing,
        )
        db.query(LiveStationSnapshot).delete(synchronize_session=False)
        # Drop any ORM instances the bulk delete bypassed so rebuilding does
        # not collide with stale identities in the session map.
        db.expunge_all()
        db.flush()
    total = db.query(AirQualityObservation).count()
    if total == 0:
        return 0

    logger.info("Bootstrapping live snapshots from %s stored observations", total)
    rows = (
        db.query(AirQualityObservation)
        .order_by(AirQualityObservation.station_id, AirQualityObservation.timestamp.asc())
        .all()
    )

    grouped: Dict[str, List[AirQualityObservation]] = defaultdict(list)
    for row in rows:
        key = row.station_id or row.station_name
        grouped[key].append(row)

    created = 0
    for station_id, station_rows in grouped.items():
        latest_time = max(
            (row.timestamp for row in station_rows if row.timestamp is not None),
            default=None,
        )
        if latest_time is None:
            continue
        latest_rows = [row for row in station_rows if row.timestamp == latest_time]
        items: List[Dict[str, Any]] = []
        for row in latest_rows:
            notes = []
            if row.data_quality_status and row.data_quality_status != QUALITY_VALID:
                notes.append(f"Stored quality status: {row.data_quality_status}")
            items.append(
                {
                    "country": row.country or "India",
                    "state": row.state or "Unknown",
                    "city": row.city or "Unknown",
                    "station_name": row.station_name,
                    "station_id": station_id,
                    "source_station_name": row.station_name,
                    "agency": _agency_from_name(row.station_name),
                    "latitude": row.latitude,
                    "longitude": row.longitude,
                    "pollutant": row.pollutant,
                    "value": row.pollutant_value,
                    "min_value": None,
                    "max_value": None,
                    "unit": row.unit or POLLUTANT_UNITS.get(row.pollutant, ""),
                    "observed_at": row.timestamp,
                    "quality_note": "; ".join(notes) if notes else None,
                    "quality_flags": [] if not notes else ["stored_quality_flag"],
                    "aqi_usable": row.aqi_usable is not False,
                    "reported_aqi": row.reported_aqi,
                }
            )

        history: Dict[str, Dict[str, List[Dict[str, Any]]]] = defaultdict(
            lambda: defaultdict(list)
        )
        since = latest_time - timedelta(hours=25)
        for row in station_rows:
            if (
                row.timestamp is not None
                and row.timestamp >= since
                and row.pollutant_value is not None
                and row.aqi_usable is not False
            ):
                history[station_id][row.pollutant].append(
                    {"timestamp": row.timestamp, "value": row.pollutant_value}
                )

        retrieval_time = max(
            (
                row.retrieval_timestamp
                for row in latest_rows
                if row.retrieval_timestamp is not None
            ),
            default=latest_time,
        )
        _snapshot_from_group(
            db,
            station_id,
            items,
            history,
            retrieval_time=retrieval_time,
            source_name="CPCB via data.gov.in (stored official observations)",
            source_url=AQI_BASE_URL,
        )
        created += 1

    db.commit()
    logger.info("Bootstrapped %s station snapshots", created)
    return created


# ---------------------------------------------------------------------------
# Full ingestion pipeline
# ---------------------------------------------------------------------------


def ingest_provider_snapshot(
    db: Session,
    *,
    trigger: str = "manual",
) -> Dict[str, Any]:
    """Run one complete provider retrieval and persistence cycle."""
    started = utcnow_naive()
    state = get_or_create_ingestion_state(db)
    state.status = "running"
    state.last_trigger = trigger
    state.last_attempt_at = started
    state.last_error = None
    db.commit()

    summary: Dict[str, Any] = {
        "status": "running",
        "trigger": trigger,
        "started_at": started.isoformat(),
    }

    try:
        fetched = fetch_provider_snapshot()
        retrieval_time = utcnow_naive()
        records, stats = normalize_records(
            fetched["records"], retrieval_time=retrieval_time
        )
        if not records:
            raise LiveSourceUnavailable(
                "Provider records could not be normalised into valid observations."
            )

        stations = upsert_stations(db, records)
        insert_stats = insert_observations(
            db, records, retrieval_time=retrieval_time
        )
        snapshots = rebuild_snapshots(
            db, records, retrieval_time=retrieval_time
        )
        pruned = prune_history(db)
        db.commit()

        provider_updated_at = _parse_provider_updated(
            fetched.get("metadata", {}).get("updated_date")
        )
        latest_snapshot = max((r["observed_at"] for r in records), default=None)

        state = get_or_create_ingestion_state(db)
        state.status = "success"
        state.last_success_at = utcnow_naive()
        state.last_error = None
        state.last_error_at = None
        state.last_records = len(fetched["records"])
        state.last_inserted = insert_stats["inserted"]
        state.last_duplicates = insert_stats["duplicates"] + stats.get("duplicates", 0)
        state.last_stations = stations
        state.last_duration_ms = int(
            (utcnow_naive() - started).total_seconds() * 1000
        )
        state.last_snapshot_time = latest_snapshot
        state.provider_updated_at = provider_updated_at
        state.next_scheduled_at = utcnow_naive() + timedelta(
            minutes=LIVE_INGESTION_INTERVAL_MINUTES
        )
        state.source_name = LIVE_SOURCE_NAME
        state.source_url = AQI_BASE_URL
        state.updated_at = utcnow_naive()
        db.commit()

        summary.update(
            {
                "status": "success",
                "records": len(fetched["records"]),
                "normalized": len(records),
                "inserted": insert_stats["inserted"],
                "duplicates": insert_stats["duplicates"],
                "pruned": pruned,
                "snapshots": snapshots,
                "stations": stations,
                "provider_updated_at": _iso(provider_updated_at),
                "latest_observation": _iso(latest_snapshot),
                "stats": stats,
            }
        )
        logger.info("Live ingestion succeeded: %s", summary)
        return summary

    except LiveSourceNotConfigured as exc:
        db.rollback()
        state = get_or_create_ingestion_state(db)
        state.status = "not_configured"
        state.last_error = str(exc)
        state.last_error_at = utcnow_naive()
        state.last_duration_ms = int(
            (utcnow_naive() - started).total_seconds() * 1000
        )
        db.commit()
        summary.update({"status": "not_configured", "error": str(exc)})
        logger.warning("Live ingestion not configured: %s", exc)
        return summary

    except LiveSourceRateLimited as exc:
        db.rollback()
        state = get_or_create_ingestion_state(db)
        state.status = "error"
        state.last_error = str(exc)
        state.last_error_at = utcnow_naive()
        db.commit()
        summary.update({"status": "rate_limited", "error": str(exc)})
        logger.warning("Live ingestion rate limited: %s", exc)
        return summary

    except Exception as exc:  # noqa: BLE001 - ingestion must log and surface errors
        db.rollback()
        state = get_or_create_ingestion_state(db)
        state.status = "error"
        state.last_error = f"{type(exc).__name__}: {exc}"[:1500]
        state.last_error_at = utcnow_naive()
        state.last_duration_ms = int(
            (utcnow_naive() - started).total_seconds() * 1000
        )
        db.commit()
        summary.update({"status": "error", "error": str(exc)})
        logger.exception("Live ingestion failed")
        return summary


# ---------------------------------------------------------------------------
# Serialisation
# ---------------------------------------------------------------------------


def _parse_json_fields(snapshot: LiveStationSnapshot) -> Dict[str, Any]:
    return {
        "readings": _json_loads(snapshot.pollutants_json, []),
        "sub_indices": _json_loads(snapshot.sub_indices_json, []),
        "sufficiency": _json_loads(snapshot.sufficiency_json, {}),
        "methodology": _json_loads(snapshot.methodology_json, {}),
        "quality": _json_loads(snapshot.quality_json, {}),
    }


def _display_aqi(snapshot: LiveStationSnapshot) -> Tuple[Optional[float], Optional[str], Optional[str]]:
    if snapshot.official_aqi is not None:
        return snapshot.official_aqi, snapshot.official_aqi_category, "official"
    if snapshot.calculated_aqi is not None:
        return (
            snapshot.calculated_aqi,
            snapshot.calculated_aqi_category,
            "calculated",
        )
    if snapshot.indicative_max_sub_index is not None:
        return (
            snapshot.indicative_max_sub_index,
            snapshot.indicative_category,
            "indicative_sub_index",
        )
    return None, None, None


def serialize_snapshot(
    snapshot: LiveStationSnapshot,
    state: Optional[LiveIngestionState],
    *,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    parsed = _parse_json_fields(snapshot)
    freshness = compute_freshness(
        snapshot.observation_time,
        snapshot.retrieval_time,
        state=state,
        now=now,
    )
    display_aqi, display_category, display_kind = _display_aqi(snapshot)

    aqi = {
        "status": snapshot.aqi_status,
        "label": (
            "Official AQI reported by the source"
            if snapshot.aqi_status == "official"
            else "CPCB AQI calculated from sufficient data"
            if snapshot.aqi_status == "calculated"
            else "Insufficient data for CPCB AQI"
            if snapshot.aqi_status == "insufficient_data"
            else "No monitoring data available"
        ),
        "official_aqi": snapshot.official_aqi,
        "official_aqi_category": snapshot.official_aqi_category,
        "calculated_aqi": snapshot.calculated_aqi,
        "calculated_aqi_category": snapshot.calculated_aqi_category,
        "indicative_max_sub_index": snapshot.indicative_max_sub_index,
        "indicative_category": snapshot.indicative_category,
        "dominant_pollutant": snapshot.dominant_pollutant,
        "sub_indices": parsed["sub_indices"],
        "sufficiency": parsed["sufficiency"],
        "methodology": parsed["methodology"],
    }

    return {
        "station_id": snapshot.station_id,
        "station_name": snapshot.station_name,
        "state": snapshot.state,
        "city": snapshot.city,
        "latitude": snapshot.latitude,
        "longitude": snapshot.longitude,
        "agency": snapshot.agency,
        "source_station_name": snapshot.source_station_name,
        "observation_time": _iso(snapshot.observation_time),
        "retrieval_time": _iso(snapshot.retrieval_time),
        "freshness": freshness,
        "aqi": aqi,
        "pollutants": parsed["readings"],
        "n_pollutants": snapshot.n_pollutants or 0,
        "n_valid_pollutants": snapshot.n_valid_pollutants or 0,
        "data_quality_status": snapshot.data_quality_status,
        "quality": parsed["quality"],
        "source": {
            "name": snapshot.source_name or LIVE_SOURCE_NAME,
            "url": snapshot.source_url or AQI_BASE_URL,
            "license": snapshot.source_license or LIVE_SOURCE_LICENSE,
            "official_aqi_in_feed": False,
        },
        "display_aqi": display_aqi,
        "display_aqi_category": display_category,
        "display_aqi_kind": display_kind,
        "is_current": freshness["is_current"],
        "is_live": freshness["is_live"],
        "distance_km": None,
        "nearby": [],
        "disclaimer": (
            "This is a monitoring-station reading, not a direct measurement at "
            "the user's location. A single station does not represent an entire "
            "city."
        ),
    }


def serialize_compact(
    snapshot: LiveStationSnapshot,
    state: Optional[LiveIngestionState],
    *,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    freshness = compute_freshness(
        snapshot.observation_time,
        snapshot.retrieval_time,
        state=state,
        now=now,
    )
    display_aqi, display_category, display_kind = _display_aqi(snapshot)
    return {
        "station_id": snapshot.station_id,
        "station_name": snapshot.station_name,
        "state": snapshot.state,
        "city": snapshot.city,
        "latitude": snapshot.latitude,
        "longitude": snapshot.longitude,
        "agency": snapshot.agency,
        "observation_time": _iso(snapshot.observation_time),
        "freshness": freshness,
        "aqi_status": snapshot.aqi_status,
        "display_aqi": display_aqi,
        "display_aqi_category": display_category,
        "display_aqi_kind": display_kind,
        "n_pollutants": snapshot.n_pollutants or 0,
        "n_valid_pollutants": snapshot.n_valid_pollutants or 0,
        "is_current": freshness["is_current"],
        "is_live": freshness["is_live"],
        "distance_km": None,
    }


# ---------------------------------------------------------------------------
# Query helpers
# ---------------------------------------------------------------------------


def _snapshots(db: Session) -> List[LiveStationSnapshot]:
    return db.query(LiveStationSnapshot).all()


def _matches_query(snapshot: LiveStationSnapshot, query: Optional[str]) -> bool:
    if not query:
        return True
    needle = query.strip().casefold()
    if not needle:
        return True
    haystack = " ".join(
        str(part or "")
        for part in (
            snapshot.station_name,
            snapshot.station_id,
            snapshot.city,
            snapshot.state,
            snapshot.agency,
        )
    ).casefold()
    return needle in haystack


def list_stations(
    db: Session,
    *,
    state: Optional[str] = None,
    city: Optional[str] = None,
    query: Optional[str] = None,
    only_current: bool = False,
    compact: bool = False,
    limit: int = 100,
    offset: int = 0,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    state_obj = get_or_create_ingestion_state(db)
    current = now or utcnow_naive()
    rows = _snapshots(db)

    filtered: List[LiveStationSnapshot] = []
    for snapshot in rows:
        if state and (snapshot.state or "").casefold() != state.casefold():
            continue
        if city and (snapshot.city or "").casefold() != city.casefold():
            continue
        if not _matches_query(snapshot, query):
            continue
        if only_current:
            freshness = compute_freshness(
                snapshot.observation_time,
                snapshot.retrieval_time,
                state=state_obj,
                now=current,
            )
            if not freshness["is_current"]:
                continue
        filtered.append(snapshot)

    filtered.sort(
        key=lambda s: (
            (s.state or "").casefold(),
            (s.city or "").casefold(),
            (s.station_name or "").casefold(),
        )
    )
    total = len(filtered)
    page = filtered[max(0, offset) : max(0, offset) + max(1, limit)]
    serializer = serialize_compact if compact else serialize_snapshot
    stations = [serializer(snapshot, state_obj, now=current) for snapshot in page]
    return {
        "total": total,
        "offset": offset,
        "limit": limit,
        "stations": stations,
        "scope": {"state": state, "city": city, "query": query},
        "note": (
            "No station values are averaged into a city or state AQI. "
            "Each entry represents one monitoring station."
        ),
    }


def list_states(
    db: Session,
    *,
    query: Optional[str] = None,
    now: Optional[datetime] = None,
) -> List[Dict[str, Any]]:
    state_obj = get_or_create_ingestion_state(db)
    current = now or utcnow_naive()
    groups: Dict[str, List[LiveStationSnapshot]] = defaultdict(list)
    for snapshot in _snapshots(db):
        if not snapshot.state:
            continue
        if query and query.strip().casefold() not in snapshot.state.casefold():
            continue
        groups[snapshot.state].append(snapshot)

    result = []
    for state_name, snapshots in groups.items():
        latest = max(
            (s.observation_time for s in snapshots if s.observation_time),
            default=None,
        )
        n_current = 0
        for snapshot in snapshots:
            freshness = compute_freshness(
                snapshot.observation_time,
                snapshot.retrieval_time,
                state=state_obj,
                now=current,
            )
            if freshness["is_current"]:
                n_current += 1
        result.append(
            {
                "state": state_name,
                "n_stations": len(snapshots),
                "n_current_stations": n_current,
                "latest_observation": _iso(latest),
                "has_current_data": n_current > 0,
            }
        )
    result.sort(key=lambda item: item["state"].casefold())
    return result


def list_cities(
    db: Session,
    *,
    state: Optional[str] = None,
    query: Optional[str] = None,
    now: Optional[datetime] = None,
) -> List[Dict[str, Any]]:
    state_obj = get_or_create_ingestion_state(db)
    current = now or utcnow_naive()
    groups: Dict[Tuple[str, str], List[LiveStationSnapshot]] = defaultdict(list)
    for snapshot in _snapshots(db):
        if not snapshot.city:
            continue
        if state and (snapshot.state or "").casefold() != state.casefold():
            continue
        if query:
            needle = query.strip().casefold()
            haystack = f"{snapshot.city} {snapshot.state}".casefold()
            if needle and needle not in haystack:
                continue
        groups[(snapshot.state or "", snapshot.city)].append(snapshot)

    result = []
    for (state_name, city_name), snapshots in groups.items():
        latest = max(
            (s.observation_time for s in snapshots if s.observation_time),
            default=None,
        )
        n_current = 0
        for snapshot in snapshots:
            freshness = compute_freshness(
                snapshot.observation_time,
                snapshot.retrieval_time,
                state=state_obj,
                now=current,
            )
            if freshness["is_current"]:
                n_current += 1
        result.append(
            {
                "state": state_name,
                "city": city_name,
                "n_stations": len(snapshots),
                "n_current_stations": n_current,
                "latest_observation": _iso(latest),
                "has_current_data": n_current > 0,
            }
        )
    result.sort(key=lambda item: (item["state"].casefold(), item["city"].casefold()))
    return result


def list_locations(
    db: Session,
    *,
    query: Optional[str] = None,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    states = list_states(db, query=None, now=now)
    cities = list_cities(db, query=None, now=now)
    need = (query or "").strip().casefold()

    city_by_state: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for city in cities:
        if need and need not in f"{city['city']} {city['state']}".casefold():
            continue
        city_by_state[city["state"]].append(city)

    output = []
    for state in states:
        state_name = state["state"]
        state_cities = city_by_state.get(state_name, [])
        if need and need not in state_name.casefold() and not state_cities:
            continue
        if need:
            state_cities = [
                city
                for city in state_cities
                if need in city["city"].casefold()
            ] or state_cities
        state_copy = dict(state)
        state_copy["cities"] = state_cities
        output.append(state_copy)

    return {
        "source": source_info(),
        "updated_at": _iso(utcnow_naive()),
        "states": output,
        "note": (
            "Coverage reflects monitoring stations that have reported at least "
            "once. Not every Indian city has a functioning station."
        ),
    }


def get_station_detail(
    db: Session,
    station_id: str,
    *,
    include_nearby: bool = True,
    now: Optional[datetime] = None,
) -> Optional[Dict[str, Any]]:
    state_obj = get_or_create_ingestion_state(db)
    current = now or utcnow_naive()
    snapshot = (
        db.query(LiveStationSnapshot)
        .filter(LiveStationSnapshot.station_id == station_id)
        .one_or_none()
    )
    if snapshot is None:
        snapshot = (
            db.query(LiveStationSnapshot)
            .filter(LiveStationSnapshot.station_name == station_id)
            .one_or_none()
        )
    if snapshot is None:
        snapshot = (
            db.query(LiveStationSnapshot)
            .filter(LiveStationSnapshot.station_name.ilike(f"%{station_id}%"))
            .order_by(LiveStationSnapshot.observation_time.desc())
            .first()
        )
    if snapshot is None:
        return None

    detail = serialize_snapshot(snapshot, state_obj, now=current)

    if include_nearby and snapshot.latitude is not None and snapshot.longitude is not None:
        cutoff = current - timedelta(hours=LIVE_RECENT_HOURS)
        nearby = find_nearby_snapshots(
            db,
            snapshot.latitude,
            snapshot.longitude,
            radius_km=LIVE_NEAREST_RADIUS_KM,
            limit=8,
            recent_cutoff=cutoff,
            include_stale=True,
        )
        nearby_items = []
        for item in nearby:
            other = item["snapshot"]
            if other.station_id == snapshot.station_id:
                continue
            card = serialize_compact(other, state_obj, now=current)
            card["distance_km"] = item["distance_km"]
            card["has_recent_data"] = item["has_recent_data"]
            nearby_items.append(card)
        detail["nearby"] = nearby_items[:6]

    return detail


def get_area(
    db: Session,
    *,
    state: Optional[str] = None,
    city: Optional[str] = None,
    limit: int = 200,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    data = list_stations(
        db,
        state=state,
        city=city,
        compact=False,
        limit=limit,
        offset=0,
        now=now,
    )
    return {
        "scope": "area" if (state or city) else "all",
        "state": state,
        "city": city,
        "total": data["total"],
        "stations": data["stations"],
        "aggregation": "none",
        "note": (
            "No official city/state AQI is calculated by averaging station AQI "
            "values. Each station is listed separately; use the station view for "
            "its individual result."
        ),
        "source": source_info(),
        "generated_at": _iso(utcnow_naive()),
    }


def nearest_stations(
    db: Session,
    latitude: float,
    longitude: float,
    *,
    radius_km: float,
    limit: int = 8,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    state_obj = get_or_create_ingestion_state(db)
    current = now or utcnow_naive()
    cutoff = current - timedelta(hours=LIVE_RECENT_HOURS)
    radius = min(max(float(radius_km), 1.0), LIVE_NEAREST_MAX_RADIUS_KM)

    nearby = find_nearby_snapshots(
        db,
        latitude,
        longitude,
        radius_km=radius,
        limit=max(limit, 1),
        recent_cutoff=cutoff,
        include_stale=True,
    )
    stations = []
    nearest_with_recent = None
    for item in nearby:
        card = serialize_snapshot(item["snapshot"], state_obj, now=current)
        card["distance_km"] = item["distance_km"]
        card["has_recent_data"] = item["has_recent_data"]
        stations.append(card)
        if nearest_with_recent is None and item["has_recent_data"]:
            nearest_with_recent = card

    nearest = stations[0] if stations else None
    if nearest_with_recent is not None:
        message = (
            "Showing the nearest monitoring station with recent valid "
            "observations. This is not a measurement at your exact location."
        )
    elif nearest is not None:
        message = (
            "No nearby station has recent valid observations. The nearest "
            "station is shown with its actual observation time and freshness; "
            "its reading is not current."
        )
    else:
        message = (
            "No monitoring station was found within the search radius. "
            "No synthetic value is created."
        )

    return {
        "reference": "browser_geolocation",
        "radius_km": radius,
        "nearest": nearest,
        "nearest_with_recent_data": nearest_with_recent,
        "stations": stations,
        "count": len(stations),
        "message": message,
        "disclaimer": (
            "A monitoring station measures at its own location. It does not "
            "measure the air at the user's exact location."
        ),
        "source": source_info(),
        "generated_at": _iso(utcnow_naive()),
    }


def _query_station_coordinates(
    db: Session, station_id: str
) -> Optional[LiveStationSnapshot]:
    return (
        db.query(LiveStationSnapshot)
        .filter(LiveStationSnapshot.station_id == station_id)
        .one_or_none()
    )


def get_history(
    db: Session,
    station_id: str,
    *,
    pollutant: Optional[str] = None,
    hours: int = 72,
    limit: int = 1000,
    now: Optional[datetime] = None,
) -> Optional[Dict[str, Any]]:
    snapshot = _query_station_coordinates(db, station_id)
    if snapshot is None:
        snapshot = (
            db.query(LiveStationSnapshot)
            .filter(LiveStationSnapshot.station_name == station_id)
            .one_or_none()
        )
    if snapshot is None:
        return None

    current = now or utcnow_naive()
    hours = max(1, min(int(hours), 24 * 30))
    limit = max(1, min(int(limit), 5000))
    since = current - timedelta(hours=hours)

    query = db.query(AirQualityObservation).filter(
        AirQualityObservation.station_id == snapshot.station_id,
        AirQualityObservation.timestamp >= since,
        AirQualityObservation.timestamp <= current + timedelta(minutes=5),
    )
    if pollutant:
        query = query.filter(AirQualityObservation.pollutant == pollutant)
    rows = query.order_by(AirQualityObservation.timestamp.asc()).all()

    grouped: Dict[str, List[AirQualityObservation]] = defaultdict(list)
    for row in rows:
        grouped[row.pollutant].append(row)

    series = []
    total_points = 0
    for pollutant_name, points in grouped.items():
        converted = []
        for row in points[-limit:]:
            sub = compute_sub_index(pollutant_name, row.pollutant_value)
            converted.append(
                {
                    "timestamp": _iso(row.timestamp),
                    "value": row.pollutant_value,
                    "unit": row.unit,
                    "sub_index": sub["sub_index"] if sub else None,
                    "category": sub["category"] if sub else None,
                    "aqi_usable": row.aqi_usable is not False,
                    "quality_status": row.data_quality_status,
                }
            )
        values = [p["value"] for p in converted if p["value"] is not None]
        total_points += len(converted)
        series.append(
            {
                "pollutant": pollutant_name,
                "unit": (
                    converted[0]["unit"]
                    if converted
                    else POLLUTANT_UNITS.get(pollutant_name, "")
                ),
                "points": converted,
                "n_points": len(converted),
                "min": round(min(values), 3) if values else None,
                "max": round(max(values), 3) if values else None,
                "latest": converted[-1] if converted else None,
            }
        )

    series.sort(key=lambda item: item["pollutant"])
    return {
        "station_id": snapshot.station_id,
        "station_name": snapshot.station_name,
        "state": snapshot.state,
        "city": snapshot.city,
        "from_time": _iso(since),
        "to_time": _iso(current),
        "hours": hours,
        "n_points": total_points,
        "available_pollutants": [item["pollutant"] for item in series],
        "series": series,
        "source": {
            "name": snapshot.source_name or LIVE_SOURCE_NAME,
            "url": snapshot.source_url or AQI_BASE_URL,
            "note": (
                "History is built from observations stored by periodic "
                "ingestion. A single provider snapshot cannot create a trend."
            ),
        },
        "note": (
            "Only stored observations are returned. No interpolation or "
            "synthetic history is generated."
        ),
    }


def get_pollutants(
    db: Session,
    *,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    counts = {
        row[0]: {
            "n_readings": row[1],
            "n_stations": row[2],
            "earliest": row[3],
            "latest": row[4],
        }
        for row in db.query(
            AirQualityObservation.pollutant,
            func.count(AirQualityObservation.id),
            func.count(func.distinct(AirQualityObservation.station_id)),
            func.min(AirQualityObservation.timestamp),
            func.max(AirQualityObservation.timestamp),
        )
        .group_by(AirQualityObservation.pollutant)
        .all()
    }

    pollutants = []
    for name in BREAKPOINTS:
        count = counts.get(name, {})
        pollutants.append(
            {
                "pollutant": name,
                "display_name": POLLUTANT_NAMES.get(name, name),
                "unit": (
                    LIVE_CO_UNIT if name == "CO" else POLLUTANT_UNITS.get(name, "")
                ),
                "averaging_period_hours": AVERAGING_HOURS.get(name, 24),
                "minimum_hours": (
                    LIVE_MIN_8H_HOURS
                    if AVERAGING_HOURS.get(name) == 8
                    else LIVE_MIN_24H_HOURS
                ),
                "included_in_aqi": not (name == "CO" and not LIVE_CO_UNIT_CONFIRMED),
                "is_primary": name in PRIMARY_POLLUTANTS,
                "breakpoints": [
                    {
                        "aqi_low": low,
                        "aqi_high": high,
                        "concentration_low": conc_low,
                        "concentration_high": conc_high,
                        "category": category,
                    }
                    for low, high, conc_low, conc_high, category in BREAKPOINTS[name]
                ],
                "n_readings": int(count.get("n_readings") or 0),
                "n_stations": int(count.get("n_stations") or 0),
                "earliest_observation": _iso(count.get("earliest")),
                "latest_observation": _iso(count.get("latest")),
            }
        )

    return {
        "source": source_info(),
        "pollutants": pollutants,
        "note": (
            "CO breakpoints are expressed in mg/m³, but the data.gov.in feed "
            "does not declare a CO unit. CO remains visible but is excluded "
            "from AQI calculation unless LIVE_CO_UNIT_CONFIRMED is enabled."
        ),
    }


def get_status(
    db: Session,
    *,
    scheduler_info: Optional[Dict[str, Any]] = None,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    current = now or utcnow_naive()
    state_obj = get_or_create_ingestion_state(db)
    snapshots = _snapshots(db)

    latest_observation = max(
        (s.observation_time for s in snapshots if s.observation_time),
        default=None,
    )
    latest_retrieval = max(
        (s.retrieval_time for s in snapshots if s.retrieval_time),
        default=None,
    )
    overall_freshness = compute_freshness(
        latest_observation,
        latest_retrieval,
        state=state_obj,
        now=current,
    )

    n_current = 0
    calculated = 0
    official = 0
    insufficient = 0
    for snapshot in snapshots:
        freshness = compute_freshness(
            snapshot.observation_time,
            snapshot.retrieval_time,
            state=state_obj,
            now=current,
        )
        if freshness["is_current"]:
            n_current += 1
        if snapshot.aqi_status == "calculated":
            calculated += 1
        elif snapshot.aqi_status == "official":
            official += 1
        elif snapshot.aqi_status == "insufficient_data":
            insufficient += 1

    n_observations = db.query(AirQualityObservation).count()
    n_states = (
        db.query(func.count(func.distinct(LiveStationSnapshot.state))).scalar() or 0
    )
    n_cities = (
        db.query(func.count(func.distinct(LiveStationSnapshot.city))).scalar() or 0
    )

    status_code = source_status(state_obj)
    warnings: List[str] = []
    if not DATA_GOV_IN_API_KEY:
        warnings.append(
            "DATA_GOV_IN_API_KEY is not configured. Scheduled retrieval from "
            "data.gov.in is disabled; only stored observations can be shown."
        )
    if status_code == "error":
        warnings.append(
            "The last provider retrieval failed. The displayed station readings "
            "may be older than the configured fresh window."
        )
    if overall_freshness["is_live"] is False:
        warnings.append(
            "No station observation is inside the live freshness window. "
            "The interface must not describe the data as live."
        )
    if not snapshots:
        warnings.append("No station snapshots are available yet.")

    return {
        "source": source_info(),
        "data": {
            "n_stations": len(snapshots),
            "n_current_stations": n_current,
            "n_states": int(n_states),
            "n_cities": int(n_cities),
            "n_snapshots": len(snapshots),
            "n_observations": n_observations,
            "latest_observation": _iso(latest_observation),
            "latest_retrieval": _iso(latest_retrieval),
            "age_minutes": overall_freshness["age_minutes"],
            "freshness": overall_freshness,
            "data_status": overall_freshness["status"],
            "data_status_label": overall_freshness["label"],
            "calculated_aqi_stations": calculated,
            "official_aqi_stations": official,
            "insufficient_data_stations": insufficient,
        },
        "ingestion": {
            "status": status_code,
            "raw_status": state_obj.status,
            "last_trigger": state_obj.last_trigger,
            "last_attempt_at": _iso(state_obj.last_attempt_at),
            "last_success_at": _iso(state_obj.last_success_at),
            "last_error": state_obj.last_error,
            "last_error_at": _iso(state_obj.last_error_at),
            "last_records": state_obj.last_records or 0,
            "last_inserted": state_obj.last_inserted or 0,
            "last_duplicates": state_obj.last_duplicates or 0,
            "last_stations": state_obj.last_stations or 0,
            "last_duration_ms": state_obj.last_duration_ms or 0,
            "last_snapshot_time": _iso(state_obj.last_snapshot_time),
            "provider_updated_at": _iso(state_obj.provider_updated_at),
            "next_scheduled_at": _iso(state_obj.next_scheduled_at),
            "scheduler": scheduler_info or {},
            "ingestion_enabled": LIVE_INGESTION_ENABLED,
            "interval_minutes": LIVE_INGESTION_INTERVAL_MINUTES,
            "request_cooldown_seconds": LIVE_REQUEST_COOLDOWN_SECONDS,
        },
        "refresh": {
            "recommended_frontend_refresh_seconds": LIVE_FRONTEND_REFRESH_SECONDS,
            "observation_update_frequency": "approximately hourly at the provider",
            "note": (
                "Refreshing the website re-reads the backend's stored snapshot. "
                "It does not create a new monitoring-station observation. Always "
                "read the observation timestamp."
            ),
        },
        "warnings": warnings,
        "limitations": [
            "The data.gov.in feed does not contain an official AQI field; an "
            "independently calculated CPCB AQI is shown only when the required "
            "averaging and pollutant-sufficiency rules are met.",
            "Station AQI values are not averaged into a city or state AQI.",
            "Not every Indian city has a functioning monitoring station.",
            "CO is visible but excluded from the AQI until its source unit is "
            "confirmed.",
        ],
        "generated_at": _iso(utcnow_naive()),
    }


# ---------------------------------------------------------------------------
# Tiny response cache
# ---------------------------------------------------------------------------

_CACHE: Dict[str, Tuple[float, Any]] = {}
_CACHE_LOCK = threading.Lock()


def cache_get(key: str) -> Optional[Any]:
    if LIVE_CACHE_TTL_SECONDS <= 0:
        return None
    now = time.monotonic()
    with _CACHE_LOCK:
        entry = _CACHE.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if expires_at < now:
            _CACHE.pop(key, None)
            return None
        return value


def cache_set(key: str, value: Any) -> None:
    if LIVE_CACHE_TTL_SECONDS <= 0:
        return
    with _CACHE_LOCK:
        _CACHE[key] = (time.monotonic() + LIVE_CACHE_TTL_SECONDS, value)


def clear_cache() -> None:
    with _CACHE_LOCK:
        _CACHE.clear()
