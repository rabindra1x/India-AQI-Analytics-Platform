"""
clean_dataset.py
================
Phase 1 - Data Acquisition / Cleaning

Normalizes the validated CPCB air-quality data without silently deleting any
readings. Questionable values are retained and carry their quality flags.

Normalization rules:
  - Pollutant names: OZONE -> O3 (standard short name)
  - Trim whitespace from state / city / station
  - Coerce latitude, longitude, min/max/avg to numeric
  - Parse last_update (IST) into a UTC timestamp column
  - Preserve all quality-flag columns from validation

Outputs:
  data/processed/india_air_quality_clean.csv
"""

import os
import sys
import glob
import datetime as dt
import pandas as pd
import numpy as np
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = ROOT / "data" / "processed"

# Map source pollutant labels to standard short names used throughout the app.
POLLUTANT_NORMALIZATION = {
    "PM2.5": "PM2.5",
    "PM10": "PM10",
    "NO2": "NO2",
    "SO2": "SO2",
    "CO": "CO",
    "OZONE": "O3",
    "NH3": "NH3",
    "Pb": "Pb",
}

IST_OFFSET = dt.timedelta(hours=5, minutes=30)


def load_latest_validated():
    """Return (dataframe, path) for the latest validated CSV."""
    files = sorted(glob.glob(str(PROCESSED_DIR / "validated_with_flags.csv")))
    if not files:
        raise FileNotFoundError(f"No validated CSV found in {PROCESSED_DIR}")
    path = files[-1]
    print(f"[clean] Loading validated file: {path}")
    df = pd.read_csv(path)
    print(f"[clean] Loaded {len(df)} rows")
    return df, path


def normalize_pollutants(df: pd.DataFrame) -> pd.DataFrame:
    df["pollutant"] = df["pollutant_id"].map(POLLUTANT_NORMALIZATION)
    unmapped = df["pollutant"].isnull()
    if unmapped.any():
        df.loc[unmapped, "pollutant"] = df.loc[unmapped, "pollutant_id"]
        print(f"[clean] Unmapped pollutant labels kept as-is: {int(unmapped.sum())}")
    return df


def trim_text(df: pd.DataFrame) -> pd.DataFrame:
    for col in ["state", "city", "station"]:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip()
            df.loc[df[col] == "nan", col] = np.nan
    return df


def coerce_numeric(df: pd.DataFrame) -> pd.DataFrame:
    for col in ["latitude", "longitude", "min_value", "max_value", "avg_value"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def parse_timestamp(df: pd.DataFrame) -> pd.DataFrame:
    """Parse last_update (IST) into timestamp_utc (timezone-aware UTC)."""
    parsed = []
    for val in df["last_update"]:
        try:
            ts_ist = dt.datetime.strptime(str(val), "%d-%m-%Y %H:%M:%S")
            ts_utc = ts_ist - IST_OFFSET
            parsed.append(ts_utc.replace(tzinfo=dt.timezone.utc))
        except (ValueError, TypeError):
            parsed.append(pd.NaT)
    df["timestamp_utc"] = parsed
    return df


def main() -> int:
    try:
        df, src_path = load_latest_validated()
    except Exception as exc:
        print(f"[FATAL] {exc!r}")
        return 1

    df = normalize_pollutants(df)
    df = trim_text(df)
    df = coerce_numeric(df)
    df = parse_timestamp(df)

    # Standard column ordering for the cleaned file.
    keep_cols = [
        "country", "state", "city", "station",
        "last_update", "timestamp_utc",
        "latitude", "longitude",
        "pollutant_id", "pollutant",
        "min_value", "max_value", "avg_value", "unit",
        "qc_missing_value", "qc_duplicate", "qc_invalid_timestamp",
        "qc_invalid_coords", "qc_negative", "qc_outlier",
        "qc_invalid_station", "qc_any_flag", "data_quality_status",
        "aqi_usable",
    ]
    existing = [c for c in keep_cols if c in df.columns]
    df = df[existing]

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    out_path = PROCESSED_DIR / "india_air_quality_clean.csv"
    df.to_csv(out_path, index=False)
    print(f"[save] Cleaned data written to {out_path} ({len(df)} rows)")
    print("[OK] Cleaning complete (no readings deleted).")
    return 0


if __name__ == "__main__":
    sys.exit(main())