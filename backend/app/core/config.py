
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









# """
# core/config.py
# ==============
# Application configuration. All settings are environment-variable driven so no
# credentials are ever hard-coded.

# Set DATA_GOV_IN_API_KEY to your registered Open Government Data Platform India
# API key for production ingestion. The public sample key is only a fallback and
# is rate-limited.
# """

# import os
# from pathlib import Path
# from dotenv import load_dotenv

# BASE_DIR = Path(__file__).resolve().parents[3]  # repository root
# ENV_FILE = BASE_DIR / ".env"
# if ENV_FILE.exists():
#     load_dotenv(ENV_FILE)

# # ---------------------------------------------------------------------------
# # Data source
# # ---------------------------------------------------------------------------
# DATA_GOV_IN_API_KEY = os.getenv("DATA_GOV_IN_API_KEY")
# AQI_RESOURCE_ID = os.getenv(
#     "AQI_RESOURCE_ID", "3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69"
# )
# AQI_BASE_URL = f"https://api.data.gov.in/resource/{AQI_RESOURCE_ID}"

# # ---------------------------------------------------------------------------
# # Database
# # ---------------------------------------------------------------------------
# # Local development: SQLite file. For production set DATABASE_URL to a
# # PostgreSQL+PostGIS connection string, e.g.
# #   postgresql+psycopg2://user:pass@host:5432/dbname
# DATABASE_URL = os.getenv(
#     "DATABASE_URL",
#     "sqlite:///" + str(BASE_DIR / "data" / "air_quality.db"),
# )

# # ---------------------------------------------------------------------------
# # API / CORS
# # ---------------------------------------------------------------------------
# API_V1_STR = "/api/v1"
# PROJECT_NAME = "India Air Quality Analytics"
# BACKEND_CORS_ORIGINS = os.getenv(
#     "BACKEND_CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
# )

# # ---------------------------------------------------------------------------
# # Ingestion
# # ---------------------------------------------------------------------------
# PAGE_LIMIT = int(os.getenv("PAGE_LIMIT", "1000"))
# PAGE_DELAY_SEC = float(os.getenv("PAGE_DELAY_SEC", "1.2"))




