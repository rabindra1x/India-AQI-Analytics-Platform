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
- Station-level AQI calculation using CPCB breakpoint/sub-index method
- State, city, station, and pollutant analytics
- Historical/trend view based on stored timestamps
- Data explorer with filtering and pagination
- CSV/JSON export API
- Data quality/validation report endpoint
- Interactive frontend pages: Home, Dashboard, Map, State, City, Pollutants, Historical, Statistics, Data, About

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
| `DATA_GOV_IN_API_KEY` | data.gov.in API key (needed for downloads) | none |
| `AQI_RESOURCE_ID` | data.gov.in dataset resource ID | `3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69` |
| `DATABASE_URL` | SQLAlchemy DB URL | local SQLite `data/air_quality.db` |
| `API_V1_STR` | API prefix | `/api/v1` |
| `BACKEND_CORS_ORIGINS` | Allowed frontend origins (comma-separated) | `http://localhost:3000,http://127.0.0.1:3000` |
| `PAGE_LIMIT` | Download page size | `1000` |
| `PAGE_DELAY_SEC` | Delay between download requests | `1.2` |

### Frontend `frontend/.env.local`

| Variable | Purpose | Default |
|---|---|---|
| `NEXT_PUBLIC_API_BASE_URL` | Backend API base URL | `http://localhost:8000/api/v1` |

## Data Quality & AQI Notes

- The pipeline keeps rows and flags quality issues instead of silently deleting readings.
- Validation flags include missing values, duplicates, invalid timestamps/coords, negatives, and physical-limit outliers.
- The AQI implementation follows CPCB breakpoint/sub-index logic.
- The dataset is a live snapshot (not a 24-hour history), so station AQI is treated as **indicative** where 16-hour sufficiency is not met.
- CO is retained in the dataset but excluded from AQI driving logic when unit confidence is insufficient (see project docs/code for rationale).

## Troubleshooting

- **Frontend shows API errors / empty data**
  - Make sure the backend is running on port `8000`.
  - Confirm `frontend/.env.local` has `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1`.
  - Check backend health: http://localhost:8000/api/v1/health

- **`DATA_GOV_IN_API_KEY is not set` when downloading**
  - Create `.env` from `.env.example` and add a valid data.gov.in API key.

- **Port already in use**
  - Run backend on another port (e.g. `--port 8001`) and update `NEXT_PUBLIC_API_BASE_URL` accordingly.

- **Stale/old data shown**
  - Re-run the data pipeline and reload the DB (delete `data/air_quality.db`, restart backend).

- **CORS error in browser**
  - Add your frontend origin to `BACKEND_CORS_ORIGINS` in `.env` and restart backend.

## Documentation

- Detailed project report: `docs/PROJECT_REPORT.md`
- HTML report: `docs/PROJECT_REPORT.html`

## License / Data Attribution

- Data is sourced from CPCB via the Government of India Open Data Platform (`data.gov.in`).
- Refer to the dataset/source license terms on data.gov.in (GODL / source-specific terms as applicable) when redistributing data.
