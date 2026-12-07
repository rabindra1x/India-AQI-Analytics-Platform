"""
download_dataset.py
===================
Phase 1 - Data Acquisition

Downloads the official Central Pollution Control Board (CPCB) real-time Air
Quality Index dataset from the Open Government Data (OGD) Platform India
(data.gov.in).

Source:
  https://data.gov.in/resource/real-time-air-quality-index-various-locations
  API endpoint: https://api.data.gov.in/resource/3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69

Authentication:
  Requires a data.gov.in API key passed as the `api-key` query parameter.
  Set the environment variable DATA_GOV_IN_API_KEY. A sample/public key is used
  only as a fallback for demonstration and is subject to rate limits.

Pagination:
  offset / limit (limit capped at 1000 records per request).

Outputs:
  data/raw/data_gov_in/air_quality_raw_<timestamp>.json   - raw API pages
  data/raw/data_gov_in/air_quality_raw_<timestamp>.csv    - combined records
  data/metadata/ingestion_log.json                         - run metadata
"""

import os
import sys
import json
import time
import csv
import datetime as dt
import requests
from pathlib import Path

from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parents[1]
# Load the repository-root .env so the script uses the same credentials as the
# backend instead of relying on a hard-coded key.
load_dotenv(ROOT / ".env")

RESOURCE_ID = os.getenv("AQI_RESOURCE_ID", "3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69")
BASE_URL = f"https://api.data.gov.in/resource/{RESOURCE_ID}"
PAGE_LIMIT = 1000          # max allowed by the OGD API
REQUEST_TIMEOUT = 60       # seconds
RETRY_ATTEMPTS = 5
RETRY_BACKOFF_SEC = 8      # base backoff, multiplied by attempt number
PAGE_DELAY_SEC = 1.2       # polite delay between pages

RAW_DIR = ROOT / "data" / "raw" / "data_gov_in"
METADATA_DIR = ROOT / "data" / "metadata"

def get_api_key() -> str:
    """Return the registered data.gov.in API key from the environment."""
    api_key = os.getenv("DATA_GOV_IN_API_KEY")
    if not api_key:
        raise RuntimeError(
            "DATA_GOV_IN_API_KEY is not set. Copy .env.example to .env and add "
            "your data.gov.in API key (register at https://data.gov.in/)."
        )
    return api_key


def build_url(api_key: str, offset: int, limit: int) -> str:
    return (
        f"{BASE_URL}?api-key={api_key}&format=json"
        f"&offset={offset}&limit={limit}"
    )


def fetch_page(session: requests.Session, api_key: str, offset: int, limit: int) -> dict:
    """Fetch a single page with retries and exponential backoff."""
    url = build_url(api_key, offset, limit)
    last_error = None
    for attempt in range(1, RETRY_ATTEMPTS + 1):
        try:
            resp = session.get(url, timeout=REQUEST_TIMEOUT)
            if resp.status_code == 429:
                wait = RETRY_BACKOFF_SEC * attempt
                print(f"    [429 rate-limited] retrying in {wait}s (attempt {attempt})")
                time.sleep(wait)
                continue
            resp.raise_for_status()
            return resp.json()
        except (requests.RequestException, ValueError) as exc:
            last_error = exc
            wait = RETRY_BACKOFF_SEC * attempt
            print(f"    [error] {exc!r}; retrying in {wait}s (attempt {attempt})")
            time.sleep(wait)
    raise RuntimeError(f"Failed to fetch page offset={offset} after {RETRY_ATTEMPTS} attempts: {last_error}")

def download_all() -> dict:
    """Download all pages of the dataset and return raw records + metadata."""
    api_key = get_api_key()
    session = requests.Session()
    session.headers.update({"Accept": "application/json", "User-Agent": "IndiaAQ-ETL/1.0"})

    all_records = []
    offset = 0
    page = 0
    total = None
    api_meta = {}

    print(f"[download] Starting download from {BASE_URL}")
    while True:
        page += 1
        print(f"[download] Page {page}: offset={offset}, limit={PAGE_LIMIT}")
        payload = fetch_page(session, api_key, offset, PAGE_LIMIT)

        if total is None:
            total = int(payload.get("total", 0))
            api_meta = {
                "index_name": payload.get("index_name"),
                "title": payload.get("title"),
                "org": payload.get("org"),
                "source": payload.get("source"),
                "version": payload.get("version"),
                "status": payload.get("status"),
                "updated_date": payload.get("updated_date"),
                "created_date": payload.get("created_date"),
                "total_records": total,
            }
            print(f"[download] API reports total_records={total}")

        records = payload.get("records", [])
        if not records:
            print(f"[download] No more records at offset={offset}; stopping.")
            break

        all_records.extend(records)
        print(f"[download] Received {len(records)} records (cumulative {len(all_records)})")

        offset += len(records)
        if total and offset >= total:
            break

        time.sleep(PAGE_DELAY_SEC)

    return all_records, api_meta


def save_raw(records: list, api_meta: dict) -> dict:
    """Persist raw JSON pages and a combined CSV; return file paths."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    METADATA_DIR.mkdir(parents=True, exist_ok=True)

    ts = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d_%H%M%S")
    raw_json_path = RAW_DIR / f"air_quality_raw_{ts}.json"
    raw_csv_path = RAW_DIR / f"air_quality_raw_{ts}.csv"

    # Save raw JSON (full API envelope for the last page + records)
    with open(raw_json_path, "w", encoding="utf-8") as fh:
        json.dump({"records": records, "api_metadata": api_meta}, fh, indent=2, ensure_ascii=False)

    # Save combined CSV
    fieldnames = [
        "country", "state", "city", "station", "last_update",
        "latitude", "longitude", "pollutant_id",
        "min_value", "max_value", "avg_value",
    ]
    with open(raw_csv_path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for rec in records:
            writer.writerow({k: rec.get(k, "") for k in fieldnames})

    print(f"[save] Wrote {len(records)} records to {raw_csv_path}")
    return {
        "raw_json": str(raw_json_path),
        "raw_csv": str(raw_csv_path),
        "record_count": len(records),
    }


def write_ingestion_log(files: dict, api_meta: dict, record_count: int) -> None:
    """Record ingestion metadata for traceability."""
    METADATA_DIR.mkdir(parents=True, exist_ok=True)
    log_path = METADATA_DIR / "ingestion_log.json"
    log_entry = {
        "retrieval_timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z"),
        "source_url": BASE_URL,
        "source_name": "Real time Air Quality Index from various locations (CPCB via data.gov.in)",
        "license": "Government Open Data License - India (GODL)",
        "frequency": "hourly (latest snapshot per station/pollutant)",
        "coverage": "All India (CPCB monitoring stations)",
        "api_metadata": api_meta,
        "files": files,
        "record_count": record_count,
        "notes": (
            "This is a live snapshot, not a historical time series. "
            "Historical coverage must be built by periodic re-ingestion. "
            "A registered data.gov.in API key is required for production use "
            "(set DATA_GOV_IN_API_KEY)."
        ),
    }
    # Append to existing log
    history = []
    if log_path.exists():
        try:
            with open(log_path, "r", encoding="utf-8") as fh:
                history = json.load(fh)
            if not isinstance(history, list):
                history = [history]
        except (json.JSONDecodeError, ValueError):
            history = []
    history.append(log_entry)
    with open(log_path, "w", encoding="utf-8") as fh:
        json.dump(history, fh, indent=2, ensure_ascii=False)
    print(f"[log] Ingestion log written to {log_path}")


def main() -> int:
    try:
        records, api_meta = download_all()
    except Exception as exc:
        print(f"[FATAL] Download failed: {exc!r}")
        return 1

    if not records:
        print("[FATAL] No records downloaded.")
        return 1

    files = save_raw(records, api_meta)
    write_ingestion_log(files, api_meta, len(records))
    print(f"[OK] Download complete: {len(records)} records.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
