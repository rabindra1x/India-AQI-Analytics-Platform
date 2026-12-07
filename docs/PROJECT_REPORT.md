# India Air Quality Analytics

### A Web-Based Platform for Analysing Real-Time CPCB Air Quality Data

---

| | |
|---|---|
| **Project Title** | India Air Quality Analytics |
| **Submitted by** | ______________________________ |
| **Roll Number** | ______________________________ |
| **Course** | ______________________________ |
| **Guided by** | ______________________________ |
| **Institution** | ______________________________ |
| **Academic Year** | ______________________________ |

---

## Table of Contents

1. [One-Minute Explanation (For Viva)](#1-one-minute-explanation-for-viva)
2. [Abstract](#2-abstract)
3. [Introduction](#3-introduction)
4. [Problem Statement](#4-problem-statement)
5. [Objectives](#5-objectives)
6. [What the System Does](#6-what-the-system-does)
7. [Data Source and Dataset](#7-data-source-and-dataset)
8. [System Architecture](#8-system-architecture)
9. [Technology Stack](#9-technology-stack)
10. [How the Data Pipeline Works](#10-how-the-data-pipeline-works)
11. [Data Quality and Cleaning](#11-data-quality-and-cleaning)
12. [How AQI Is Calculated](#12-how-aqi-is-calculated)
13. [Important Data Decisions](#13-important-data-decisions)
14. [Database Design](#14-database-design)
15. [Backend API](#15-backend-api)
16. [Frontend Pages](#16-frontend-pages)
17. [How to Run the Project](#17-how-to-run-the-project)
18. [Results](#18-results)
19. [Limitations](#19-limitations)
20. [Future Scope](#20-future-scope)
21. [Conclusion](#21-conclusion)
22. [Glossary](#22-glossary)
23. [Possible Viva Questions and Answers](#23-possible-viva-questions-and-answers)
24. [Appendix: Project Folder Structure](#24-appendix-project-folder-structure)

---

## 1. One-Minute Explanation (For Viva)

> "My project is called **India Air Quality Analytics**. It collects real air-quality
> data from the Government of India's open data platform, which comes from CPCB
> monitoring stations across the country. The data is downloaded, checked, cleaned,
> and converted into a standard format. Then the system calculates the Air Quality
> Index, or AQI, using the official CPCB formula. A FastAPI backend stores the data
> in a database and serves it through a REST API. A Next.js frontend displays the
> results as dashboards, charts, a map, and data tables. The project has information
> on **31 states, 296 cities, 581 stations, and 4,067 observations**. The main goal
> is to make air pollution data easy to understand for ordinary people, students,
> and researchers."

---

## 2. Abstract

Air pollution is a serious health problem in India. Government agencies collect
air-quality data from monitoring stations, but the raw data is technical and hard
for a normal person to understand. This project builds a complete web application
that downloads this public data, validates it, calculates the Air Quality Index
(AQI), stores it in a database, and presents it through an easy-to-use website.

The system has four main parts:

1. **Data pipeline** – downloads and prepares the data.
2. **Database** – stores the cleaned observations.
3. **Backend API** – answers questions like "What is the AQI in Delhi?".
4. **Frontend website** – shows dashboards, maps, charts, and tables.

The project uses **Python, FastAPI, SQLAlchemy, pandas, SQLite, Next.js, React,
TypeScript, and Tailwind CSS**.

---

## 3. Introduction

The air we breathe affects our health every day. Tiny particles like **PM2.5** and
**PM10** can enter our lungs and cause breathing problems, heart disease, and other
illnesses. To control pollution, we first need to measure it.

The Central Pollution Control Board (CPCB) of India runs monitoring stations in
many cities. These stations measure pollutants such as:

- **PM2.5** – very fine dust particles
- **PM10** – slightly larger dust particles
- **NO2** – nitrogen dioxide (mostly from vehicles)
- **SO2** – sulphur dioxide (mostly from burning coal and fuel)
- **CO** – carbon monoxide (from incomplete burning)
- **O3** – ground-level ozone
- **NH3** – ammonia (mostly from agriculture and waste)

The data is published on **data.gov.in**, the Government of India's open data
platform. However, the data is a large table of numbers. Most people cannot read
it or understand what it means.

This project solves that problem by converting raw numbers into clear information:
the **Air Quality Index**, charts, rankings, and maps.

---

## 4. Problem Statement

The raw CPCB data has several problems:

1. **It is hard to understand.** A value like "PM2.5 = 180" means nothing to a
   normal person.
2. **It is spread across thousands of rows.** There are records for many
   pollutants, stations, cities, and states.
3. **It contains missing and duplicate values.** Some readings are blank or
   repeated.
4. **There is no simple way to compare places.** A user cannot easily see which
   city or state is more polluted.
5. **There is no single AQI value for each station.** The data gives pollutant
   concentrations, not the final AQI.

Therefore, we need a system that **cleans the data, calculates AQI, stores it
properly, and presents it in a simple visual form**.

---

## 5. Objectives

The main objectives of this project are:

1. Download real air-quality data from data.gov.in.
2. Validate the data and identify missing, duplicate, or impossible values.
3. Clean and standardise the data into one consistent format.
4. Calculate the CPCB Air Quality Index for each monitoring station.
5. Store the processed data in a database.
6. Build a REST API so other applications can use the data.
7. Build a website with dashboards, charts, maps, and tables.
8. Make the information easy to understand for non-technical users.

---

## 6. What the System Does

The finished system allows a user to:

- See the **national summary**: number of states, cities, stations, and records.
- View a **dashboard** with the most important pollution indicators.
- See the **AQI of each station**, sorted from most polluted to least polluted.
- Browse data **state by state** and **city by city**.
- View **pollutant statistics** such as average, median, minimum, and maximum.
- See **historical trends** of pollution.
- View a **map** of monitoring stations.
- Explore the **raw processed data** in a searchable table.
- **Export** data as CSV or JSON.
- Check the **quality of the data** (how many values are missing or flagged).

---

## 7. Data Source and Dataset

| Item | Details |
|---|---|
| **Source** | Central Pollution Control Board (CPCB) |
| **Platform** | Open Government Data Platform India (data.gov.in) |
| **Dataset** | "Real time Air Quality Index from various locations" |
| **Resource ID** | `3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69` |
| **Data type** | Live snapshot (one reading per station per pollutant) |
| **Total records** | 4,067 |
| **Monitoring stations** | 581 |
| **Cities** | 296 |
| **States / Union Territories** | 31 |
| **Pollutants** | PM2.5, PM10, NO2, SO2, CO, O3, NH3 |

Each row in the raw data contains:

- State, city, and station name
- Latitude and longitude
- Pollutant name
- Minimum, maximum, and average value
- Last update time

> **Note:** This dataset is a *snapshot*, not a full history. It tells us the
> current reading at each station, not the readings for the whole day. This is an
> important limitation, explained later in the report.

---

## 8. System Architecture

The project follows a simple **three-layer architecture**:

```text
+-------------------------------------------------------------+
|                        USER'S BROWSER                       |
|          Next.js + React + TypeScript + Tailwind            |
|   Dashboard | Map | State | City | Pollutants | Data Table  |
+-----------------------------+-------------------------------+
                              |
                              | HTTP / JSON (REST API)
                              |
+-----------------------------v-------------------------------+
|                      FASTAPI BACKEND                        |
|   Endpoints | Validation | AQI calculation | Analytics       |
|                     SQLAlchemy ORM                          |
+-----------------------------+-------------------------------+
                              |
                              |
+-----------------------------v-------------------------------+
|                         DATABASE                            |
|                  SQLite (development)                       |
|  Observations | Stations | Data Sources | Ingestion Logs    |
+-------------------------------------------------------------+
                              ^
                              |
+-----------------------------+-------------------------------+
|                      DATA PIPELINE                          |
|  Download -> Validate -> Clean -> Transform -> Summaries    |
|                (Python + pandas + numpy)                    |
+-------------------------------------------------------------+
```

### Layers explained simply

1. **Data pipeline (behind the scenes):** prepares the data. It runs like a
   factory line: download → check → clean → convert → summarise.
2. **Database:** a storehouse where the prepared data is kept.
3. **Backend API:** a waiter. The website asks for data, and the API fetches it
   from the database and returns it.
4. **Frontend:** the visible part. It shows the data as cards, charts, tables,
   and maps.

---

## 9. Technology Stack

| Layer | Technology | Why it was used |
|---|---|---|
| Data processing | Python, pandas, numpy | Powerful tools for handling large tables of data |
| Backend framework | FastAPI | Fast, modern, automatically creates API documentation |
| Database toolkit | SQLAlchemy | Lets Python talk to the database safely |
| Database | SQLite | Simple file-based database, perfect for development |
| Frontend framework | Next.js 14 (React 18) | Modern website framework with routing and fast rendering |
| Language (frontend) | TypeScript | JavaScript with type checking, fewer bugs |
| Styling | Tailwind CSS | Quick, consistent page design |
| HTTP client | requests | Downloads data from data.gov.in |
| API testing | pytest, httpx | Checks that the API works correctly |

---

## 10. How the Data Pipeline Works

The pipeline has five steps. Each step is a separate Python script.

```text
Step 1        Step 2         Step 3       Step 4          Step 5
Download  ->  Validate   ->  Clean    ->  Transform   ->  Summarise
(raw CSV)     (flags)        (fixed)      (AQI + DB)      (reports)
```

### Step 1: Download (`download_dataset.py`)

- Connects to the data.gov.in API using an API key.
- Downloads the latest air-quality records.
- Saves them as a raw CSV file in `data/raw/data_gov_in/`.

### Step 2: Validate (`validate_dataset.py`)

- Checks for missing values.
- Checks for duplicate rows.
- Checks for invalid timestamps and coordinates.
- Checks for negative values.
- Checks for physically impossible values (for example, PM2.5 above 500 µg/m³).
- Adds a **quality flag** to every row: `VALID` or `FLAGGED`.

### Step 3: Clean (`clean_dataset.py`)

- Renames `OZONE` to `O3` for consistency.
- Removes extra spaces from state, city, and station names.
- Converts numbers from text to actual numeric values.
- Converts the last-update time from Indian Standard Time (IST) to Coordinated
  Universal Time (UTC).
- **Does not delete any readings.** All values are kept, but doubtful values are
  marked with flags.

### Step 4: Transform (`transform_dataset.py`)

- Creates the final standard dataset.
- Calculates sub-indices and the overall AQI for each station.
- Creates a station list, state summary, and city summary.
- Writes a **data dictionary** that explains every column.

### Step 5: Summarise (`generate_summaries.py`)

- Creates a pollutant summary (mean, median, min, max).
- Creates an AQI readiness report.
- Creates a data freshness report (how old the data is).

### Processed output files

| File | What it contains |
|---|---|
| `india_air_quality.csv` | Main cleaned dataset with AQI |
| `monitoring_stations.csv` | List of all stations |
| `state_summary.csv` | Statistics for each state |
| `city_summary.csv` | Statistics for each city |
| `pollutant_summary.csv` | Statistics for each pollutant |
| `aqi_readiness.csv` | Which stations have enough data for AQI |
| `validation_report.json` | Results of data checking |
| `freshness_report.json` | How old the data is |
| `data_dictionary.json` | Meaning of every column |

---

## 11. Data Quality and Cleaning

Real-world data is never perfect. This project follows a clear rule:

> **Never silently delete data. Mark it, keep it, and explain it.**

### Quality flags

Every row gets a quality status:

- **VALID** – the row passed all checks.
- **FLAGGED** – the row has a problem and needs review.

The system also has a separate column called **`aqi_usable`**:

- `True` – the reading can be used to calculate AQI.
- `False` – the reading must **not** be used (for example, it is missing).

### Current validation results

| Check | Count |
|---|---|
| Total rows | 4,067 |
| Valid rows | 3,666 |
| Flagged rows | 401 |
| Rows usable for AQI | 3,698 |
| Missing values | 369 |
| Duplicate rows | 36 |
| Negative values | 0 |
| Invalid timestamps | 0 |
| Invalid coordinates | 0 |
| Physically impossible values | 0 |

### Why duplicates are still usable

A duplicate row contains the **same valid reading** as another row. Removing both
copies would cause us to lose a real measurement. Therefore, duplicates are
reported but still allowed in the AQI calculation.

### Why we do not use a simple statistical outlier rule

A common method is to mark values far from the average as "outliers". But air
pollution naturally varies a lot. A clean hill station may have PM2.5 = 20, while
Delhi in winter may have PM2.5 = 300. A statistical rule would wrongly mark Delhi's
real pollution as an error. Therefore, this project uses **physical limits**
instead, such as PM2.5 above 500 µg/m³ being impossible.

---

## 12. How AQI Is Calculated

### What is AQI?

The **Air Quality Index (AQI)** is a single number that tells us how polluted the
air is. Instead of reading seven different pollutant values, a person can look at
one number and understand the situation.

### AQI categories (CPCB)

| AQI Range | Category | Meaning |
|---|---|---|
| 0 – 50 | Good | Clean air |
| 51 – 100 | Satisfactory | Acceptable |
| 101 – 200 | Moderate | Sensitive people should be careful |
| 201 – 300 | Poor | Breathing discomfort |
| 301 – 400 | Very Poor | Respiratory illness on long exposure |
| 401 – 500 | Severe | Serious health effects |

### Step 1: Calculate the sub-index for each pollutant

Each pollutant has its own breakpoint table. The sub-index is calculated using
linear interpolation:

```text
Sub-index = ((I_high - I_low) / (C_high - C_low)) × (C - C_low) + I_low
```

Where:

- `C` = measured concentration
- `C_low`, `C_high` = concentration range of the bracket
- `I_low`, `I_high` = AQI range of the bracket

**Example:** Suppose PM2.5 = 45 µg/m³.

- This falls in the bracket 30–60 µg/m³.
- That bracket maps to AQI 51–100.

```text
Sub-index = ((100 - 51) / (60 - 30)) × (45 - 30) + 51
          = (49 / 30) × 15 + 51
          = 24.5 + 51
          = 75.5
```

So the PM2.5 sub-index is **75.5**, which is in the "Satisfactory" category.

### Step 2: Calculate the overall AQI

> **Overall AQI = the highest (worst) valid sub-index among all pollutants.**

The pollutant with the worst sub-index is called the **driving pollutant**. For
example, if PM2.5 gives 75, PM10 gives 90, and NO2 gives 40, then the overall AQI
is **90** (driven by PM10).

### Step 3: Apply the official data rule

The official CPCB method requires:

1. At least **three pollutants**, and
2. One of them must be **PM2.5 or PM10**, and
3. At least **16 hours of data**.

Because this project uses a **single live snapshot**, the 16-hour rule cannot be
met. Therefore, the AQI shown is labelled **"indicative"**, and the API returns
`aqi_data_sufficient = false`. This is honest and scientifically correct.

---

## 13. Important Data Decisions

A good project does not only write code. It also explains difficult decisions.
These are the three most important ones.

### Decision 1: CO (carbon monoxide) is excluded from AQI

CPCB breakpoints for CO are written in **mg/m³**, but all other pollutants are in
**µg/m³**. The data.gov.in feed does **not declare the unit** for CO. The raw CO
values are also strange:

- If we treat them as **mg/m³**, CO becomes the worst pollutant at almost every
  station, which is not realistic.
- If we treat them as **µg/m³**, the values are far too low.

Because the unit is unconfirmed, the project keeps CO in the dataset (so it is
still visible) but **does not let CO drive the AQI**. This follows the
precautionary advice of independent data users. The unit is shown as
`unconfirmed`, and the code documents how to enable CO again once the unit is
confirmed.

### Decision 2: AQI is capped at 500

The official CPCB scale ends at **500 (Severe)**. The project does not invent a
category such as "Severe+". Any value above 500 is reported as **Severe**.

### Decision 3: Real pollution is not treated as an error

As explained earlier, the system uses physical limits rather than statistical
outlier rules. This prevents genuine high-pollution readings from being removed.

---

## 14. Database Design

The database has five tables.

```text
+----------------------+        +---------------------------+
|   monitoring_stations|        |  air_quality_observations |
+----------------------+        +---------------------------+
| station_id (PK)      |<------>| id (PK)                   |
| station_name         |        | observation_id (unique)   |
| state                |        | station_id (FK)           |
| city                 |        | timestamp                 |
| latitude             |        | pollutant                 |
| longitude            |        | pollutant_value           |
| agency               |        | unit                      |
| n_pollutants_reported|        | calculated_aqi            |
| last_update          |        | aqi_category              |
+----------------------+        | data_quality_status       |
                                | aqi_usable                |
+----------------------+        | subindices_json           |
|     data_sources     |        +---------------------------+
+----------------------+
| id (PK)              |        +---------------------------+
| name                 |        |      ingestion_logs       |
| url                  |        +---------------------------+
| license              |        | id (PK)                   |
| frequency            |        | source_name               |
| coverage             |        | record_count              |
+----------------------+        | status                    |
                                | message                   |
+----------------------+        +---------------------------+
|  data_quality_flags  |
+----------------------+
| id (PK)              |
| observation_id       |
| check_name           |
| flag_value           |
| description          |
+----------------------+
```

### Simple explanation of each table

- **monitoring_stations** – one row per station.
- **air_quality_observations** – one row per pollutant reading at a station.
- **data_sources** – information about where the data came from.
- **data_quality_flags** – details of any quality problems.
- **ingestion_logs** – a record of each data-loading operation.

The relationship between stations and observations is **one-to-many**: one
station has many observations.

---

## 15. Backend API

The backend exposes a REST API under `/api/v1`. The API documentation is
automatically available at **`/docs`**.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Check whether the API is running |
| GET | `/coverage` | National totals and dataset coverage |
| GET | `/states` | List of states |
| GET | `/cities` | List of cities |
| GET | `/stations` | List of stations |
| GET | `/pollutants` | List of pollutants |
| GET | `/air-quality/latest` | Latest observations |
| GET | `/air-quality/historical` | Observations in a date range |
| GET | `/air-quality/state/{state}` | Observations for a state |
| GET | `/air-quality/city/{city}` | Observations for a city |
| GET | `/analytics/national` | National statistics |
| GET | `/analytics/state` | Statistics for all states |
| GET | `/analytics/state/{state}` | Detailed state statistics |
| GET | `/analytics/city` | Statistics for all cities |
| GET | `/analytics/city/{city}` | Detailed city statistics |
| GET | `/analytics/trends` | Pollution trends over time |
| GET | `/analytics/pollutants` | Statistics for all pollutants |
| GET | `/pollutants/{name}/stats` | Statistics for one pollutant |
| GET | `/aqi/categories` | AQI categories and their ranges |
| GET | `/aqi/stations` | AQI for each station |
| GET | `/data/export` | Download data as CSV or JSON |
| GET | `/data/quality` | Data quality report |

### Example response (simplified)

```json
{
  "station": "Railway Colony, Guwahati - PCBA",
  "city": "Guwahati",
  "overall_aqi": 439.41,
  "overall_aqi_category": "Severe",
  "n_pollutants": 5,
  "aqi_data_sufficient": false
}
```

---

## 16. Frontend Pages

The website is built with Next.js. Each page has a clear purpose.

| Page | Route | What the user sees |
|---|---|---|
| Home | `/` and `/home` | Introduction, coverage numbers, quick links |
| Dashboard | `/dashboard` | Key indicators and AQI overview |
| Map | `/map` | Monitoring stations on a map |
| State | `/state` | State-wise pollution summary |
| City | `/city` | City-wise pollution summary |
| Pollutants | `/pollutants` | Statistics for each pollutant |
| Historical | `/historical` | Pollution trends over time |
| Statistics | `/statistics` | National and comparative statistics |
| Data | `/data` | Data explorer and export |
| About | `/about` | Project information and methodology |

### Design features

- Simple navigation bar and sidebar.
- Colour-coded AQI (green for Good, red for Severe).
- Loading messages and error messages with a retry button.
- Responsive layout (works on mobile and desktop).
- Data tables with filtering and pagination.

---

## 17. How to Run the Project

### Requirements

- Python 3.11 or newer
- Node.js 18 or newer
- A data.gov.in API key (only needed to download fresh data)

### Step 1: Start the backend

Open a terminal in the project root:

```powershell
.\venv\Scripts\python.exe -m pip install -r backend\requirements.txt

cd backend
..\venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Open http://localhost:8000/docs to see the API documentation.

### Step 2: Start the frontend

Open a second terminal in the project root:

```powershell
cd frontend
npm install
Copy-Item .env.example .env.local
npm run dev
```

Open http://localhost:3000.

### Step 3 (optional): Refresh the data

Create a `.env` file in the project root and add your API key:

```text
DATA_GOV_IN_API_KEY=your_key_here
```

Then run the pipeline:

```powershell
.\venv\Scripts\python.exe scripts\download_dataset.py
.\venv\Scripts\python.exe scripts\validate_dataset.py
.\venv\Scripts\python.exe scripts\clean_dataset.py
.\venv\Scripts\python.exe scripts\transform_dataset.py
.\venv\Scripts\python.exe scripts\generate_summaries.py
```

Delete `data\air_quality.db` and restart the backend so it loads the new data.

### Step 4: Run the tests

```powershell
cd backend
..\venv\Scripts\python.exe -m pytest tests -q
```

---

## 18. Results

The project was tested on a real dataset downloaded on **7 December 2026**.

### Data coverage

| Metric | Value |
|---|---|
| Total observations | 4,067 |
| Monitoring stations | 581 |
| Cities | 296 |
| States / Union Territories | 31 |
| Pollutants | 7 |

### AQI distribution (per station)

| AQI Category | Number of Stations |
|---|---|
| Good | 5 |
| Satisfactory | 72 |
| Moderate | 150 |
| Poor | 114 |
| Very Poor | 184 |
| Severe | 13 |
| No AQI (no valid PM reading) | 43 |
| **Total** | **581** |

### AQI statistics

| Statistic | Value |
|---|---|
| Minimum | 26.67 |
| Median | 240.60 |
| Mean | 228.90 |
| Maximum | 439.41 |
| Standard deviation | 101.70 |

### System verification

| Test | Result |
|---|---|
| Backend unit tests | 15 passed |
| API endpoints tested | 21 returned HTTP 200 |
| Frontend lint | No errors or warnings |
| Frontend production build | Successful (15 routes) |

### What these results mean

- Most stations fall in **Very Poor** or **Moderate** categories.
- 13 stations are in the **Severe** category.
- 43 stations could not get an AQI because they had no valid PM2.5 or PM10
  reading.
- The highest AQI is **439.41**, which is in the Severe range.
- These values are realistic for Indian winter conditions and are much more
  believable than the earlier calculation, which made almost every station
  "Severe" because of the CO unit problem.

---

## 19. Limitations

No project is perfect. The honest limitations are:

1. **Single snapshot only.** The dataset is one moment in time, not a full day.
   Therefore, the official 16-hour AQI rule cannot be met, and the AQI is
   "indicative".
2. **CO unit is unconfirmed.** CO is shown but excluded from the AQI until the
   unit is verified.
3. **Some stations have no AQI.** 43 stations do not have a valid PM2.5 or PM10
   reading.
4. **SQLite is used for development.** For a large production system, PostgreSQL
   with PostGIS would be better.
5. **No user accounts.** The current system is read-only and public.
6. **Dependence on data.gov.in.** If the government API is slow or rate-limited,
   fresh data cannot be downloaded.
7. **Snapshot freshness.** The data becomes stale over time and must be
   re-downloaded.

---

## 20. Future Scope

The project can be extended in the following ways:

1. **Scheduled automatic downloads** every hour using a scheduler such as cron or
   APScheduler.
2. **Historical database** built over months and years for real trend analysis.
3. **PostgreSQL + PostGIS** for production use and advanced map queries.
4. **User accounts and alerts** so users can receive notifications when AQI is
   dangerous.
5. **Machine learning forecasting** to predict tomorrow's AQI.
6. **Mobile application** using the same REST API.
7. **Confirm the CO unit** with CPCB and include CO in the AQI.
8. **Multilingual interface** in Hindi and other Indian languages.
9. **Health advisories** based on AQI categories.
10. **Docker deployment** for easy installation on any server.

---

## 21. Conclusion

This project successfully converts raw government air-quality data into a useful,
easy-to-understand web application. It covers 581 monitoring stations across 31
states and 296 cities, calculates the CPCB Air Quality Index, stores the data in a
database, and presents it through a modern website.

The most important learning from this project is that **data quality matters as
much as code**. Real data contains missing values, duplicates, inconsistent units,
and misleading extremes. A good system does not hide these problems; it detects
them, documents them, and handles them carefully.

The project also demonstrates a complete real-world workflow:

```text
Data collection -> Validation -> Cleaning -> Transformation
-> Database -> API -> User Interface
```

This makes it a practical example of a full-stack data engineering and web
development project.

---

## 22. Glossary

| Term | Simple meaning |
|---|---|
| **AQI** | Air Quality Index – one number that shows how polluted the air is |
| **CPCB** | Central Pollution Control Board, the government body that monitors air quality |
| **PM2.5** | Very fine dust particles smaller than 2.5 micrometres |
| **PM10** | Dust particles smaller than 10 micrometres |
| **NO2** | Nitrogen dioxide, a gas mostly from vehicles |
| **SO2** | Sulphur dioxide, a gas from burning coal and fuel |
| **CO** | Carbon monoxide, a gas from incomplete burning |
| **O3** | Ozone, a gas formed by chemical reactions in sunlight |
| **NH3** | Ammonia, a gas from agriculture and waste |
| **Sub-index** | The AQI score for one pollutant |
| **Breakpoint** | A range of concentration that maps to a range of AQI |
| **API** | A way for two programs to talk to each other |
| **REST** | A common style for building web APIs |
| **Database** | An organised storehouse of data |
| **SQLite** | A simple database stored in one file |
| **ORM** | A tool that lets Python work with database tables as objects |
| **CSV** | A simple text file with comma-separated values |
| **JSON** | A text format for structured data |
| **ETL** | Extract, Transform, Load – the process of preparing data |
| **Snapshot** | A reading taken at one moment in time |
| **Flag** | A marker that shows a data-quality problem |

---

## 23. Possible Viva Questions and Answers

### Q1. What is the main purpose of your project?

To collect real air-quality data from the government, calculate the AQI, and show
it in a simple website so that anyone can understand pollution levels.

### Q2. Why did you choose FastAPI?

FastAPI is fast, easy to write, and automatically generates API documentation. It
also works very well with Python's data libraries.

### Q3. Why did you choose Next.js and React?

Next.js provides a modern, fast frontend with routing and good performance. React
makes it easy to build reusable components such as cards and tables.

### Q4. What is AQI?

AQI is a single number that summarises the pollution level. It is calculated from
the worst pollutant sub-index. Lower is better.

### Q5. How is the overall AQI calculated?

First, calculate a sub-index for each pollutant using the CPCB breakpoint formula.
Then take the highest sub-index as the overall AQI.

### Q6. Why are some stations missing an AQI?

Because the official method needs PM2.5 or PM10. If a station has no valid PM
reading, we cannot calculate a meaningful AQI.

### Q7. Why is your AQI called "indicative"?

The official method needs at least 16 hours of data. We only have a single
snapshot, so we cannot meet that rule. We show the value but clearly mark it as
indicative.

### Q8. Why did you exclude CO from AQI?

The data source does not declare the unit for CO. If we guess the wrong unit, CO
dominates the AQI and gives unrealistic results. So we keep CO visible but do not
let it drive the AQI until the unit is confirmed.

### Q9. How did you handle missing and duplicate data?

We did not delete anything. Every row is kept and marked with quality flags. A
separate `aqi_usable` column tells the calculation which readings are safe to use.

### Q10. What is the difference between reported AQI and calculated AQI?

Reported AQI is the value given by the source. Calculated AQI is the value our
system computes from pollutant concentrations using the CPCB formula. The source
does not provide a final AQI in this dataset, so we calculate it ourselves.

### Q11. What database did you use and why?

SQLite, because it is simple, requires no separate server, and is perfect for
development. The code can switch to PostgreSQL by changing one environment
variable.

### Q12. How do you ensure the data is correct?

We validate timestamps, coordinates, negative values, missing values, duplicates,
and physically impossible values. We also produce a validation report so the
results can be checked.

### Q13. What was the biggest challenge?

Handling real-world data quality, especially the CO unit ambiguity and avoiding
the mistake of deleting genuine high-pollution readings as "outliers".

### Q14. What did you learn from this project?

I learned how to build a complete data pipeline, design a database, create a REST
API, connect a modern frontend, and make careful decisions about messy real-world
data.

### Q15. Can this project be used in real life?

Yes. The architecture is suitable for a real system. With scheduled data updates,
a production database, and confirmed units, it could be deployed publicly.

---

## 24. Appendix: Project Folder Structure

```text
air quality analytics/
|
+-- backend/                      # FastAPI backend
|   +-- app/
|   |   +-- api/v1/               # API endpoints
|   |   +-- core/                 # configuration
|   |   +-- database/             # database connection
|   |   +-- models/               # database tables
|   |   +-- schemas/              # response models
|   |   +-- services/             # AQI, analytics, ingestion
|   +-- tests/                    # automated tests
|   +-- requirements.txt
|
+-- data/
|   +-- raw/                      # downloaded raw data
|   +-- processed/                # cleaned and processed data
|   +-- metadata/                 # data dictionary, freshness report
|   +-- air_quality.db            # SQLite database
|
+-- frontend/                     # Next.js website
|   +-- app/                      # pages and routes
|   +-- components/               # reusable UI components
|   +-- lib/                      # API client and helpers
|   +-- public/                   # static assets
|   +-- package.json
|
+-- scripts/                      # data pipeline
|   +-- download_dataset.py
|   +-- validate_dataset.py
|   +-- clean_dataset.py
|   +-- transform_dataset.py
|   +-- generate_summaries.py
|
+-- docs/                         # documentation
+-- .env.example                  # environment variable template
+-- test_api.py                   # API connection test
```

---

### End of Report

> **Tip for presentation:** Start with the one-minute explanation in Section 1,
> then show the live dashboard, then explain the pipeline diagram in Section 10,
> and finish with the AQI example in Section 12. That gives a clear story from
> problem to solution.
