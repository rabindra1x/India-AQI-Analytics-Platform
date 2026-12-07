"""
generate_summaries.py
=====================
Phase 1 - Data Acquisition / Summaries

Produces additional analytical summary tables from the processed dataset:
  - pollutant_summary.csv   : per-pollutant stats (mean, median, min, max, count)
  - aqi_readiness.csv       : stations with sufficient data for overall AQI
  - freshness_report.json   : data currency / staleness report
"""

import sys
import json
import glob
import datetime as dt
import pandas as pd
import numpy as np
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = ROOT / "data" / "processed"
METADATA_DIR = ROOT / "data" / "metadata"


def load_standard():
    files = sorted(glob.glob(str(PROCESSED_DIR / "india_air_quality.csv")))
    if not files:
        raise FileNotFoundError(f"No standard CSV found in {PROCESSED_DIR}")
    path = files[-1]
    print(f"[summary] Loading: {path}")
    return pd.read_csv(path, parse_dates=["timestamp"]), path


def pollutant_summary(df):
    rows = []
    for pol, g in df.groupby("pollutant"):
        vals = g["pollutant_value"].dropna()
        rows.append({
            "pollutant": pol,
            "unit": g["unit"].iloc[0] if len(g) else "",
            "n_records": int(len(g)),
            "n_valid": int(vals.count()),
            "mean": round(float(vals.mean()), 2) if len(vals) else np.nan,
            "median": round(float(vals.median()), 2) if len(vals) else np.nan,
            "min": round(float(vals.min()), 2) if len(vals) else np.nan,
            "max": round(float(vals.max()), 2) if len(vals) else np.nan,
            "std": round(float(vals.std()), 2) if len(vals) > 1 else np.nan,
        })
    return pd.DataFrame(rows)


def aqi_readiness(df):
    """Per-station: does it have enough data for an overall AQI?"""
    rows = []
    for station, g in df.groupby("station_name"):
        # Count only pollutants that actually have a valid concentration.
        valid = g[g["pollutant_value"].notna()]
        n_pol = int(valid["pollutant"].nunique())
        has_primary = bool(set(valid["pollutant"]) & {"PM2.5", "PM10"})
        meets_minimum = bool(n_pol >= 3 and has_primary)
        rows.append({
            "station": station,
            "state": g["state"].iloc[0],
            "city": g["city"].iloc[0],
            "n_pollutants": n_pol,
            "has_pm25_or_pm10": has_primary,
            # Pollutant-count readiness only. The official CPCB AQI also needs
            # >=16 hours of data, which a single live snapshot never has.
            "meets_pollutant_minimum": meets_minimum,
            "aqi_data_sufficient": False,
            "overall_aqi": g["overall_aqi"].iloc[0] if "overall_aqi" in g.columns else None,
        })
    return pd.DataFrame(rows)


def freshness_report(df):
    # Normalize to timezone-aware UTC so arithmetic always works, even if a
    # CSV was written with naive timestamps.
    timestamps = pd.to_datetime(df["timestamp"], utc=True, errors="coerce").dropna()
    latest = timestamps.max()
    earliest = timestamps.min()
    now_utc = dt.datetime.now(dt.timezone.utc)
    if pd.isna(latest):
        return {
            "report_generated_utc": now_utc.isoformat().replace("+00:00", "Z"),
            "earliest_timestamp": None,
            "latest_timestamp": None,
            "data_age_minutes": None,
            "stale": True,
            "total_records": int(len(df)),
            "n_stations": int(df["station_name"].nunique()),
            "n_states": int(df["state"].nunique()),
            "n_cities": int(df["city"].nunique()),
        }
    age_min = (now_utc - latest.to_pydatetime()).total_seconds() / 60.0
    return {
        "report_generated_utc": now_utc.isoformat().replace("+00:00", "Z"),
        "earliest_timestamp": str(earliest),
        "latest_timestamp": str(latest),
        "data_age_minutes": round(age_min, 2),
        "stale": bool(age_min > 120),
        "total_records": int(len(df)),
        "n_stations": int(df["station_name"].nunique()),
        "n_states": int(df["state"].nunique()),
        "n_cities": int(df["city"].nunique()),
    }


def main():
    try:
        df, path = load_standard()
    except Exception as exc:
        print(f"[FATAL] {exc!r}")
        return 1
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    METADATA_DIR.mkdir(parents=True, exist_ok=True)

    psum = pollutant_summary(df)
    aready = aqi_readiness(df)
    fresh = freshness_report(df)

    psum_path = PROCESSED_DIR / "pollutant_summary.csv"
    aready_path = PROCESSED_DIR / "aqi_readiness.csv"
    fresh_path = METADATA_DIR / "freshness_report.json"

    psum.to_csv(psum_path, index=False)
    aready.to_csv(aready_path, index=False)
    with open(fresh_path, "w", encoding="utf-8") as fh:
        json.dump(fresh, fh, indent=2, ensure_ascii=False)

    print(f"[save] {psum_path} ({len(psum)} pollutants)")
    print(f"[save] {aready_path} ({len(aready)} stations)")
    print(f"[save] {fresh_path}")
    print(f"[OK] Summaries generated. Data age: {fresh['data_age_minutes']} min, stale={fresh['stale']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())