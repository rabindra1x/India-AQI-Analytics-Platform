
"""
Application configuration for India Air Quality Analytics.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# Directory structure
BACKEND_DIR = Path(__file__).resolve().parents[2]
BASE_DIR = Path(__file__).resolve().parents[3]

# Load local .env during development
ENV_FILE = BASE_DIR / ".env"

if ENV_FILE.exists():
    load_dotenv(ENV_FILE)

# -------------------------------------------------------------------
# Environment
# -------------------------------------------------------------------

IS_VERCEL = (
    os.getenv("VERCEL") == "1"
    or bool(os.getenv("VERCEL_ENV"))
)

# -------------------------------------------------------------------
# Database configuration
# -------------------------------------------------------------------

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    if IS_VERCEL:
        raise RuntimeError(
            "DATABASE_URL is missing. "
            "Configure Neon PostgreSQL in Vercel Environment Variables."
        )

    # Local development only
    DATABASE_URL = (
        "sqlite:///" + str(BASE_DIR / "data" / "air_quality.db")
    )

# Normalize PostgreSQL URLs for psycopg2
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace(
        "postgres://",
        "postgresql+psycopg2://",
        1,
    )

elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace(
        "postgresql://",
        "postgresql+psycopg2://",
        1,
    )

# -------------------------------------------------------------------
# Dataset configuration
# -------------------------------------------------------------------

PROCESSED_DATA_DIR = Path(
    os.getenv(
        "PROCESSED_DATA_DIR",
        str(BACKEND_DIR / "data" / "processed"),
    )
)

# -------------------------------------------------------------------
# Data.gov.in configuration
# -------------------------------------------------------------------

DATA_GOV_IN_API_KEY = os.getenv("DATA_GOV_IN_API_KEY")

AQI_RESOURCE_ID = os.getenv(
    "AQI_RESOURCE_ID",
    "3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69",
)

AQI_BASE_URL = (
    f"https://api.data.gov.in/resource/{AQI_RESOURCE_ID}"
)

# -------------------------------------------------------------------
# API configuration
# -------------------------------------------------------------------

API_V1_STR = "/api/v1"

PROJECT_NAME = "India Air Quality Analytics"

BACKEND_CORS_ORIGINS = os.getenv(
    "BACKEND_CORS_ORIGINS",
    "http://localhost:3000,http://127.0.0.1:3000",
)

# -------------------------------------------------------------------
# Ingestion configuration
# -------------------------------------------------------------------

PAGE_LIMIT = int(os.getenv("PAGE_LIMIT", "1000"))

PAGE_DELAY_SEC = float(os.getenv("PAGE_DELAY_SEC", "1.2"))


# -------------------------------------------------------------------
# Live AQI tracking configuration
# -------------------------------------------------------------------
# The data.gov.in "Real time Air Quality Index from various locations"
# resource is the documented public source. It requires a registered
# API key and is paginated with offset/limit (max 1000 records/page).
# Credentials stay on the backend; they are never sent to the browser.

def _env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


def _env_int(name: str, default: int, minimum: int | None = None) -> int:
    try:
        value = int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        value = default
    if minimum is not None:
        value = max(minimum, value)
    return value


def _env_float(name: str, default: float, minimum: float | None = None) -> float:
    try:
        value = float(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        value = default
    if minimum is not None:
        value = max(minimum, value)
    return value


# Provider URLs (documented public resources only).
DATA_GOV_IN_RESOURCE_PAGE = (
    "https://data.gov.in/resource/real-time-air-quality-index-various-locations"
)
CPCB_CCR_URL = "https://app.cpcbccr.com/ccr"
CPCB_CCR_DOCS_URL = "https://app.cpcbccr.com/ccr_docs"
LIVE_DATASET_TITLE = "Real time Air Quality Index from various locations"
LIVE_SOURCE_NAME = "CPCB via data.gov.in (Real time AQI)"
LIVE_SOURCE_LICENSE = "Government Open Data License - India (GODL)"

# The provider updates its station snapshot roughly hourly. The backend
# ingestion cycle is configurable and must not be presented as if every
# station produced a new observation at each cycle.
LIVE_INGESTION_ENABLED = _env_bool("LIVE_INGESTION_ENABLED", True)
LIVE_INGESTION_INTERVAL_MINUTES = _env_int(
    "LIVE_INGESTION_INTERVAL_MINUTES", 60, minimum=5
)
LIVE_PAGE_LIMIT = min(1000, _env_int("LIVE_PAGE_LIMIT", PAGE_LIMIT, minimum=1))
LIVE_PAGE_DELAY_SEC = _env_float("LIVE_PAGE_DELAY_SEC", PAGE_DELAY_SEC, minimum=0.0)
LIVE_API_TIMEOUT_SECONDS = _env_int("LIVE_API_TIMEOUT_SECONDS", 60, minimum=5)
LIVE_API_RETRY_ATTEMPTS = _env_int("LIVE_API_RETRY_ATTEMPTS", 5, minimum=1)
LIVE_API_RETRY_BACKOFF_SECONDS = _env_float(
    "LIVE_API_RETRY_BACKOFF_SECONDS", 8.0, minimum=0.5
)
LIVE_REQUEST_COOLDOWN_SECONDS = _env_int(
    "LIVE_REQUEST_COOLDOWN_SECONDS", 600, minimum=0
)
# Number of days of live-ingested observations to keep. 0 keeps history
# indefinitely. Only rows created by the live pipeline (observation ids
# prefixed with ``live-``) are pruned; analytical ETL rows are never touched.
LIVE_HISTORY_RETENTION_DAYS = _env_int(
    "LIVE_HISTORY_RETENTION_DAYS", 0, minimum=0
)

# Freshness windows. A reading is only labelled "live" inside
# LIVE_FRESH_MINUTES; older observations are explicitly delayed/stale.
LIVE_FRESH_MINUTES = _env_int("LIVE_FRESH_MINUTES", 90, minimum=5)
LIVE_RECENT_HOURS = _env_int("LIVE_RECENT_HOURS", 6, minimum=1)
LIVE_DELAYED_HOURS = _env_int("LIVE_DELAYED_HOURS", 24, minimum=1)
LIVE_STALE_HOURS = _env_int("LIVE_STALE_HOURS", 72, minimum=1)

# CPCB methodology controls.
# CO breakpoints are expressed in mg/m3, but the data.gov.in feed does not
# declare a CO unit. Keep it visible but excluded from the AQI until the
# deployment confirms the source unit.
LIVE_CO_UNIT_CONFIRMED = _env_bool("LIVE_CO_UNIT_CONFIRMED", False)
LIVE_CO_UNIT = os.getenv("LIVE_CO_UNIT", "mg/m3" if LIVE_CO_UNIT_CONFIRMED else "unconfirmed")
LIVE_MIN_24H_HOURS = _env_int("LIVE_MIN_24H_HOURS", 16, minimum=1)
LIVE_MIN_8H_HOURS = _env_int("LIVE_MIN_8H_HOURS", 6, minimum=1)
# Set true only if the provider's average is verified to be the required
# 24-hour (or 8-hour for CO/O3) average. Default false keeps the system
# conservative: provider averages are displayed as indicative sub-indices
# but do not create an official-methodology AQI.
LIVE_SOURCE_AVG_IS_REQUIRED_PERIOD = _env_bool(
    "LIVE_SOURCE_AVG_IS_REQUIRED_PERIOD", False
)

# Geolocation search defaults.
LIVE_NEAREST_RADIUS_KM = _env_float("LIVE_NEAREST_RADIUS_KM", 100.0, minimum=1.0)
LIVE_NEAREST_MAX_RADIUS_KM = _env_float(
    "LIVE_NEAREST_MAX_RADIUS_KM", 500.0, minimum=1.0
)

# Small in-process cache for serialized live responses.
LIVE_CACHE_TTL_SECONDS = _env_int("LIVE_CACHE_TTL_SECONDS", 300, minimum=0)

# Frontend hint: how often the page may re-read the backend. This does not
# change the station observation rate.
LIVE_FRONTEND_REFRESH_SECONDS = _env_int(
    "LIVE_FRONTEND_REFRESH_SECONDS", 300, minimum=30
)


