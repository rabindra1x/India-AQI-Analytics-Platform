#Live website

https://india-aqi-analytics-platform-k1otk234e-myself-5fec.vercel.app/


# India Air Quality Analytics

A full-stack web application for exploring real-time air quality data from CPCB monitoring stations across India. The project ingests data from the Government of India's Open Data Platform (`data.gov.in`), validates and cleans it, calculates CPCB Air Quality Index (AQI) values, serves the data through a FastAPI backend, and visualizes it in a Next.js dashboard.

## Project Overview

- **Data source:** CPCB "Real time Air Quality Index from various locations" dataset on [data.gov.in](https://data.gov.in/)
- **Resource ID:** `3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69`
- **Coverage (current processed dataset):** 31 states/UTs, 296 cities, 581 stations, 4,067 observations
- **Pollutants tracked:** PM2.5, PM10, NO2, SO2, CO, O3, NH3
- **Data type:** Live snapshot (one latest reading per station/pollutant), not a full historical time series

## Features

- National coverage summary (states, cities, stations, records, freshness)
- **Live AQI Tracker** page with city/state search, station selection, browser geolocation, interactive station map, pollutant readings, observation timestamps and stored-history trends
- Station-level AQI calculation using CPCB breakpoint/sub-index method
- State, city, station, and pollutant analytics
- Historical/trend view based on stored timestamps
- Data explorer with filtering and pagination
- CSV/JSON export API
- Data quality/validation report endpoint
- Interactive frontend pages: Home, Dashboard, **Live AQI**, Map, State, City, Pollutants, Historical, Statistics, Data, About

## Tech Stack

| Layer | Technologies |
|---|---|
| Frontend | Next.js 14, React 18, TypeScript, Tailwind CSS |
| Backend | FastAPI, Uvicorn, SQLAlchemy, Pydantic |
| Data/ETL | Python, pandas, numpy, requests |
| Database | SQLite by default (configurable via `DATABASE_URL`, e.g. PostgreSQL) |
| Testing | pytest, FastAPI/Starlette test client, httpx |

## Repository Structure

```text
air quality analytics/
├── backend/                  # FastAPI application
│   ├── app/
│   │   ├── api/v1/           # REST API endpoints
│   │   ├── core/             # Configuration (env-driven)
│   │   ├── database/         # SQLAlchemy engine/session
│   │   ├── models/           # DB models
│   │   ├── schemas/          # API response schemas
│   │   └── services/         # AQI, analytics, ingestion logic
│   ├── tests/                # Backend tests
│   ├── requirements.txt
│   └── requirements-dev.txt
├── frontend/                 # Next.js web app
│   ├── app/                  # App Router pages
│   ├── components/           # UI components
│   ├── lib/                  # API client/helpers
│   ├── .env.example
│   └── package.json
├── scripts/                  # Data pipeline scripts
│   ├── download_dataset.py
│   ├── validate_dataset.py
│   ├── clean_dataset.py
│   ├── transform_dataset.py
│   └── generate_summaries.py
├── data/
│   ├── processed/            # Cleaned CSVs used by the app
│   ├── metadata/             # Data dictionary/freshness/ingestion logs
│   └── air_quality.db        # Local SQLite DB (created/used at runtime)
├── docs/                     # Project report/documentation
├── .env.example              # Root environment template
└── README.md
```

## Prerequisites

- **Python** 3.11+ (recommended)
- **Node.js** 18+ and npm
- **data.gov.in API key** (only required if you want to download fresh data)

> The repository already includes processed CSV files in `data/processed/`, so you can run the app without downloading new data.

## Quick Start (Run Locally)

### 1. Clone / open the project

```powershell
cd "C:\path\to\air quality analytics"
```

### 2. Set up the backend (Python)

Create/activate a virtual environment (if you don't already have one):

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

Install backend dependencies:

```powershell
pip install -r backend\requirements.txt
```

(Optional, for tests)

```powershell
pip install -r backend\requirements-dev.txt
```

### 3. Configure environment variables

Create a root `.env` file from the template:

```powershell
Copy-Item .env.example .env
```

Edit `.env` as needed:

```env
# Required only for fresh downloads from data.gov.in
DATA_GOV_IN_API_KEY=your_data_gov_in_api_key_here

# Optional (defaults shown)
AQI_RESOURCE_ID=3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69
API_V1_STR=/api/v1
BACKEND_CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
PAGE_LIMIT=1000
PAGE_DELAY_SEC=1.2

# Optional: use PostgreSQL instead of local SQLite
# DATABASE_URL=postgresql+psycopg2://user:password@localhost:5432/airquality
```

### 4. Run the backend API

From the `backend` directory:

```powershell
cd backend
..\venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Backend URLs:

- API root: http://localhost:8000/
- Swagger docs: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
- Health check: http://localhost:8000/api/v1/health

On startup, the backend initializes the database and loads processed CSV data into SQLite if the database is empty.

### 5. Run the frontend (Next.js)

Open a second terminal:

```powershell
cd frontend
npm install
Copy-Item .env.example .env.local
npm run dev
```

Frontend URL:

- http://localhost:3000

The frontend reads the backend base URL from `frontend/.env.local`:

```env
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1
```

## How to Use the App

1. Start the backend first (`uvicorn` on port `8000`).
2. Start the frontend (`next dev` on port `3000`).
3. Open `http://localhost:3000`.
4. Use the sidebar/navigation to explore:
   - **Dashboard** for national AQI overview
   - **Live AQI** for near-real-time station tracking, city search and browser geolocation
   - **Map** for station locations
   - **State/City** for regional drill-down
   - **Pollutants** for pollutant statistics
   - **Historical** for trend view
   - **Data** for table/export/quality details

## Data Pipeline (Refresh Data)

The ETL pipeline scripts are in `scripts/`. Run them from the project root (with the virtual environment active).

### 1. Download latest raw data (requires API key)

```powershell
.\venv\Scripts\python.exe scripts\download_dataset.py
```

This saves raw files under `data/raw/data_gov_in/` and updates `data/metadata/ingestion_log.json`.

### 2. Validate raw data

```powershell
.\venv\Scripts\python.exe scripts\validate_dataset.py
```

### 3. Clean and normalize

```powershell
.\venv\Scripts\python.exe scripts\clean_dataset.py
```

### 4. Transform and compute AQI outputs

```powershell
.\venv\Scripts\python.exe scripts\transform_dataset.py
```

### 5. Generate summaries/reports

```powershell
.\venv\Scripts\python.exe scripts\generate_summaries.py
```

### 6. Reload into the app database

The backend loads processed CSVs into the database when it is empty. After regenerating processed data, delete the local DB and restart the backend:

```powershell
Remove-Item .\data\air_quality.db -ErrorAction SilentlyContinue
cd backend
..\venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

## API Endpoints (Summary)

Base URL: `http://localhost:8000/api/v1`

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Service health and record count |
| GET | `/coverage` | National coverage and freshness |
| GET | `/states` | List of states |
| GET | `/cities?state=...` | List of cities (optional state filter) |
| GET | `/stations?state=...&city=...` | Monitoring stations |
| GET | `/pollutants` | Available pollutants |
| GET | `/air-quality/latest` | Latest observations (filterable, paginated) |
| GET | `/air-quality/historical` | Historical observations (filterable) |
| GET | `/air-quality/state/{state}` | Observations for a state |
| GET | `/air-quality/city/{city}` | Observations for a city |
| GET | `/analytics/national` | National statistics |
| GET | `/analytics/state` | State-level summary |
| GET | `/analytics/state/{state}` | State detail |
| GET | `/analytics/city` | City-level summary |
| GET | `/analytics/city/{city}` | City detail |
| GET | `/analytics/trends` | Time-series averages |
| GET | `/analytics/pollutants` | Pollutant statistics |
| GET | `/pollutants/{pollutant}/stats` | Single pollutant stats |
| GET | `/aqi/categories` | CPCB AQI category ranges |
| GET | `/aqi/stations` | Station AQI summary |
| GET | `/live/locations` | States and cities with monitoring coverage (live cache) |
| GET | `/live/states` | Covered states with current-station counts |
| GET | `/live/cities?state=...&query=...` | Covered cities with current-station counts |
| GET | `/live/stations?state=...&city=...&query=...` | Stations with latest snapshot and freshness |
| GET | `/live/aqi?state=...&city=...` | Per-station AQI for an area (never a city average) |
| GET | `/live/station/{station_id}` | One station: AQI, pollutants, freshness, nearby stations |
| GET | `/live/nearest-station?lat=...&lon=...` | Nearest station(s) to browser coordinates |
| GET | `/live/pollutants` | Pollutant metadata, units, breakpoints and coverage |
| GET | `/live/history?station_id=...` | Stored observation history for a station |
| GET | `/live/status` | Source, freshness, ingestion and scheduler status |
| POST | `/live/refresh` | Ask the backend to re-read the provider snapshot now |
| GET | `/data/export` | Export data (`format=json` or `format=csv`) |
| GET | `/data/quality` | Validation/data quality report |

For full request/response schemas, use Swagger UI at `/docs`.

## Running Tests

### Backend tests

From the project root (with venv active):

```powershell
cd backend
..\venv\Scripts\python.exe -m pytest tests -q
```

### Frontend lint/build

```powershell
cd frontend
npm run lint
npm run build
```

## Environment Variables

### Root `.env` (backend + scripts)

| Variable | Purpose | Default |
|---|---|---|
| `DATA_GOV_IN_API_KEY` | data.gov.in API key (downloads + scheduled live ingestion) | none |
| `AQI_RESOURCE_ID` | data.gov.in dataset resource ID | `3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69` |
| `DATABASE_URL` | SQLAlchemy DB URL | local SQLite `data/air_quality.db` |
| `API_V1_STR` | API prefix | `/api/v1` |
| `BACKEND_CORS_ORIGINS` | Allowed frontend origins (comma-separated) | `http://localhost:3000,http://127.0.0.1:3000` |
| `PAGE_LIMIT` | Download page size | `1000` |
| `PAGE_DELAY_SEC` | Delay between download requests | `1.2` |

### Live AQI / scheduled ingestion (optional)

These variables tune the live tracker and the periodic data.gov.in retrieval. See `.env.example` for the full list.

| Variable | Purpose | Default |
|---|---|---|
| `LIVE_INGESTION_ENABLED` | Enable the periodic provider scheduler | `true` |
| `LIVE_INGESTION_INTERVAL_MINUTES` | Backend re-read interval (provider updates roughly hourly) | `60` |
| `LIVE_PAGE_LIMIT` | data.gov.in page size (max 1000) | `1000` |
| `LIVE_API_RETRY_ATTEMPTS` | Attempts per provider request | `5` |
| `LIVE_API_RETRY_BACKOFF_SECONDS` | Exponential backoff base | `8` |
| `LIVE_REQUEST_COOLDOWN_SECONDS` | Minimum gap between manual/provider retrievals | `600` |
| `LIVE_HISTORY_RETENTION_DAYS` | Days of live-ingested history to keep (0 = indefinitely) | `0` |
| `LIVE_FRESH_MINUTES` | Window in which a reading is labelled "latest" | `90` |
| `LIVE_RECENT_HOURS` | Window for "updated recently" | `6` |
| `LIVE_DELAYED_HOURS` | Window for "delayed observation" | `24` |
| `LIVE_STALE_HOURS` | Window before data is "unavailable" | `72` |
| `LIVE_CO_UNIT_CONFIRMED` | Include CO in AQI only if source unit is verified | `false` |
| `LIVE_MIN_24H_HOURS` | Minimum hours for a 24-hour average | `16` |
| `LIVE_MIN_8H_HOURS` | Minimum hours for an 8-hour average | `6` |
| `LIVE_NEAREST_RADIUS_KM` | Initial geolocation search radius | `100` |
| `LIVE_NEAREST_MAX_RADIUS_KM` | Maximum geolocation search radius | `500` |
| `LIVE_CACHE_TTL_SECONDS` | Backend response cache | `300` |
| `LIVE_FRONTEND_REFRESH_SECONDS` | Frontend auto-refresh hint | `300` |

### Frontend `frontend/.env.local`

| Variable | Purpose | Default |
|---|---|---|
| `NEXT_PUBLIC_API_BASE_URL` | Backend API base URL | `http://localhost:8000/api/v1` |

## Live AQI Tracker

The **Live AQI** page (`/live-aqi`) is a near-real-time module built on the documented data.gov.in resource. It is not a scraper of undocumented CPCB endpoints.

### How data flows

1. The backend reads `DATA_GOV_IN_API_KEY` from the environment. The key never leaves the backend and is never included in API responses or frontend JavaScript.
2. On startup, the backend builds a per-station latest snapshot from observations already stored in the database, so the page works immediately after deployment.
3. When `LIVE_INGESTION_ENABLED=true` and an API key is present, an in-process asyncio task re-reads the provider every `LIVE_INGESTION_INTERVAL_MINUTES`, validates/normalises records, appends new observations, updates the latest snapshot and refreshes the freshness status.
4. `POST /api/v1/live/refresh` can trigger a retrieval on demand, subject to `LIVE_REQUEST_COOLDOWN_SECONDS`. The provider publishes roughly hourly snapshots; refreshing the page or calling the endpoint does not create a new station measurement.

If no API key is configured, the app still serves stored observations with their real observation and retrieval timestamps, and the status endpoint explicitly reports `not_configured`. No synthetic values are generated.

> **Deployment note:** the scheduler is an in-process task intended for a single backend instance. If you run multiple workers, run ingestion in exactly one dedicated worker/cron job (or disable it in the others) to avoid duplicate provider requests.

### Freshness and status labels

The UI never calls old data "live". The backend classifies every reading:

| Status | Meaning |
|---|---|
| `latest` | Inside the fresh window; still the latest available provider reading, not a new measurement caused by a page refresh |
| `recent` | Recent but older than the fresh window |
| `delayed` | Delayed observation; not current |
| `stale` | Stale data; must not be described as live |
| `unavailable` | No current monitoring data; last stored observation shown only for context |

The station observation timestamp is always displayed separately from the backend retrieval timestamp.

### AQI labelling

- The data.gov.in feed does **not** contain an official AQI field. Official AQI is shown only when a provider actually supplies one.
- A **calculated** CPCB AQI is produced only when at least three pollutants have satisfied averaging periods and at least one is PM2.5 or PM10.
- Otherwise the page shows **insufficient data** plus indicative pollutant sub-indices; it does not invent an overall AQI.
- Station values are never averaged into an official city or state AQI. Missing city coverage is shown as "No current monitoring data available", with coverage suggestions and nearby reporting stations listed separately.
- CO remains visible but is excluded from AQI calculation until its source unit is confirmed (`LIVE_CO_UNIT_CONFIRMED`).

### Geolocation

"Use My Location" asks the browser for coordinates, sends them only for that request, and returns the nearest monitoring station with recent valid observations when one exists. The page always states that this is a monitoring-station reading, not a measurement at the user's exact location. Manual city search works without granting location permission.

## Data Quality & AQI Notes

- The pipeline keeps rows and flags quality issues instead of silently deleting readings.
- Validation flags include missing values, duplicates, invalid timestamps/coords, negatives, and physical-limit outliers.
- The AQI implementation follows CPCB breakpoint/sub-index logic.
- The dataset is a live snapshot (not a 24-hour history), so station AQI is treated as **indicative** where 16-hour sufficiency is not met. The live module exposes this distinction explicitly rather than labelling indicative values as a full AQI.
- CO is retained in the dataset but excluded from AQI driving logic when unit confidence is insufficient (see project docs/code for rationale).
- Live history grows only through periodic ingestion. A single provider snapshot cannot create a trend; the history chart shows stored observations only, with no interpolation.

## Troubleshooting

- **Frontend shows API errors / empty data**
  - Make sure the backend is running on port `8000`.
  - Confirm `frontend/.env.local` has `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1`.
  - Check backend health: http://localhost:8000/api/v1/health

- **`DATA_GOV_IN_API_KEY is not set` when downloading or refreshing live data**
  - Create `.env` from `.env.example` and add a valid data.gov.in API key.
  - The live page still works from stored observations; `/api/v1/live/status` reports `not_configured` and never fabricates new values.

- **Live page says "Delayed observation", "Stale data" or "Data unavailable"**
  - This is the correct label for an older observation. Check the station observation timestamp and the backend retrieval timestamp; refreshing the page does not create a new station reading.
  - To try a fresh provider retrieval, configure an API key and use "Check source now" or `POST /api/v1/live/refresh`.

- **Port already in use**
  - Run backend on another port (e.g. `--port 8001`) and update `NEXT_PUBLIC_API_BASE_URL` accordingly.

- **Stale/old data shown in the analytical pages**
  - Re-run the data pipeline and reload the DB (delete `data/air_quality.db`, restart backend). The Live AQI page labels its own freshness independently.

- **CORS error in browser**
  - Add your frontend origin to `BACKEND_CORS_ORIGINS` in `.env` and restart backend.

## Documentation

- Detailed project report: `docs/PROJECT_REPORT.md`
- HTML report: `docs/PROJECT_REPORT.html`

## License / Data Attribution

- Data is sourced from CPCB via the Government of India Open Data Platform (`data.gov.in`).
- Refer to the dataset/source license terms on data.gov.in (GODL / source-specific terms as applicable) when redistributing data.
