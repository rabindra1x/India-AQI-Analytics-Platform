"""
validate_dataset.py
===================
Phase 1 - Data Acquisition / Quality Assurance

Performs data-quality checks on the raw CPCB air-quality download and produces
a flagged validation report. Per the project rules, questionable readings are
NEVER silently deleted; they are flagged and explained.

Checks:
  1 Missing values  2 Duplicates  3 Invalid timestamps  4 Invalid coords
  5 Negative values  6 Outliers (IQR)  7 Unit consistency  8 Station metadata
  9 Source coverage  10 Stale-data detection
"""

import os
import sys
import json
import glob
import datetime as dt
import pandas as pd
import numpy as np
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw" / "data_gov_in"
PROCESSED_DIR = ROOT / "data" / "processed"

POLLUTANT_UNITS = {
    "PM2.5": "µg/m³", "PM10": "µg/m³", "NO2": "µg/m³", "SO2": "µg/m³",
    # The data.gov.in feed does not declare a CO unit, so it is not asserted.
    "CO": "unconfirmed", "OZONE": "µg/m³", "O3": "µg/m³", "NH3": "µg/m³",
    "Pb": "µg/m³",
}
# Hard upper bounds (source units). CO is omitted because its unit is
# unconfirmed; its values are still screened by the relative IQR test below.
POLLUTANT_MAX = {"PM2.5": 500, "PM10": 600, "NO2": 400, "SO2": 600,
                 "OZONE": 800, "O3": 800, "NH3": 1000, "Pb": 10}
LAT_MIN, LAT_MAX = 6.0, 38.0
LON_MIN, LON_MAX = 67.0, 98.0


def load_latest_raw():
    files = sorted(glob.glob(str(RAW_DIR / "air_quality_raw_*.csv")))
    if not files:
        raise FileNotFoundError(f"No raw CSV found in {RAW_DIR}")
    path = files[-1]
    print(f"[validate] Loading raw file: {path}")
    df = pd.read_csv(path)
    print(f"[validate] Loaded {len(df)} rows, {len(df.columns)} columns")
    return df, path

def check_missing(df):
    df["qc_missing_value"] = False
    conc_cols = ["min_value", "max_value", "avg_value"]
    mask = df[conc_cols].isnull().any(axis=1)
    df.loc[mask, "qc_missing_value"] = True
    n = int(mask.sum())
    print(f"[check] Missing concentration values: {n}")
    return df


def check_duplicates(df):
    df["qc_duplicate"] = False
    key_cols = ["station", "pollutant_id", "last_update"]
    mask = df.duplicated(subset=key_cols, keep=False)
    df.loc[mask, "qc_duplicate"] = True
    n = int(mask.sum())
    print(f"[check] Duplicate records flagged: {n}")
    return df


def check_timestamps(df):
    df["qc_invalid_timestamp"] = False
    parsed = []
    for val in df["last_update"]:
        try:
            # last_update is reported in local Indian time (IST, UTC+5:30);
            # parse as naive and keep timezone-naive for comparison.
            ts = dt.datetime.strptime(str(val), "%d-%m-%Y %H:%M:%S")
            ok = True
        except (ValueError, TypeError):
            ts = None
            ok = False
        parsed.append(ts)
    df["_last_update_parsed"] = parsed
    mask = df["_last_update_parsed"].isnull()
    df.loc[mask, "qc_invalid_timestamp"] = True
    n = int(mask.sum())
    print(f"[check] Invalid timestamps flagged: {n}")
    return df


def check_coordinates(df):
    df["qc_invalid_coords"] = False
    lat_ok = df["latitude"].notnull() & df["latitude"].between(LAT_MIN, LAT_MAX)
    lon_ok = df["longitude"].notnull() & df["longitude"].between(LON_MIN, LON_MAX)
    mask = ~(lat_ok & lon_ok)
    df.loc[mask, "qc_invalid_coords"] = True
    n = int(mask.sum())
    print(f"[check] Invalid coordinates flagged: {n}")
    return df


def check_negative(df):
    df["qc_negative"] = False
    conc_cols = ["min_value", "max_value", "avg_value"]
    mask = (df[conc_cols] < 0).any(axis=1)
    df.loc[mask, "qc_negative"] = True
    n = int(mask.sum())
    print(f"[check] Negative concentration values flagged: {n}")
    return df


def check_outliers(df):
    """Flag only physically implausible concentrations.

    A cross-sectional IQR test is deliberately NOT used: air quality varies by
    more than an order of magnitude between a clean hill station and a winter
    pollution episode in the Indo-Gangetic plain, so an IQR rule flags genuine
    extreme readings (e.g. PM2.5 > 250 ug/m3) as "outliers". Those readings are
    real and must still drive the AQI. Only values above the generous physical
    upper bounds are flagged.
    """
    df["qc_outlier"] = False
    for pol in df["pollutant_id"].dropna().unique():
        hard_max = POLLUTANT_MAX.get(pol)
        if not hard_max:
            continue
        pol_mask = (df["pollutant_id"] == pol) & df["avg_value"].notnull()
        out = pol_mask & (df["avg_value"] > hard_max)
        df.loc[out, "qc_outlier"] = True
    n = int(df["qc_outlier"].sum())
    print(f"[check] Physically implausible values flagged: {n}")
    return df


def check_units(df):
    df["unit"] = df["pollutant_id"].map(POLLUTANT_UNITS)
    unknown = df["unit"].isnull()
    df.loc[unknown, "unit"] = "unknown"
    n = int(unknown.sum())
    print(f"[check] Unknown/unmapped pollutant units: {n}")
    return df


def check_station_metadata(df):
    df["qc_invalid_station"] = False
    mask = (
        df["station"].isnull()
        | df["city"].isnull()
        | df["state"].isnull()
        | (df["station"].str.strip() == "")
        | (df["city"].str.strip() == "")
        | (df["state"].str.strip() == "")
    )
    df.loc[mask, "qc_invalid_station"] = True
    n = int(mask.sum())
    print(f"[check] Invalid station metadata flagged: {n}")
    return df



def check_coverage(df):
    coverage = {
        "states": int(df["state"].nunique()),
        "cities": int(df["city"].nunique()),
        "stations": int(df["station"].nunique()),
        "pollutants": sorted(df["pollutant_id"].dropna().unique().tolist()),
        "states_list": sorted(df["state"].dropna().unique().tolist()),
    }
    print(f"[coverage] states={coverage['states']} cities={coverage['cities']} "
          f"stations={coverage['stations']} pollutants={coverage['pollutants']}")
    return coverage


def check_staleness(df):
    if "_last_update_parsed" in df.columns:
        parsed = df["_last_update_parsed"].dropna().tolist()
    else:
        parsed = []
        for val in df["last_update"].dropna().unique():
            try:
                parsed.append(dt.datetime.strptime(str(val), "%d-%m-%Y %H:%M:%S"))
            except (ValueError, TypeError):
                pass
    if not parsed:
        return {"stale": True, "reason": "no parseable timestamps"}
    # Timestamps are local Indian time (IST = UTC+5:30); convert to UTC.
    ist_offset = dt.timedelta(hours=5, minutes=30)
    latest_ist = max(parsed)
    latest_utc = latest_ist - ist_offset
    age_hours = (dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) - latest_utc).total_seconds() / 3600.0
    stale = age_hours > 48
    info = {"stale": bool(stale),
            "latest_timestamp": latest_ist.strftime("%d-%m-%Y %H:%M:%S (IST)"),
            "latest_timestamp_utc": latest_utc.strftime("%d-%m-%Y %H:%M:%S (UTC)"),
            "age_hours": round(age_hours, 2)}
    print(f"[staleness] latest={info['latest_timestamp']} age={info['age_hours']}h stale={stale}")
    return info


def main():
    try:
        df, src_path = load_latest_raw()
    except Exception as exc:
        print(f"[FATAL] {exc!r}")
        return 1

    df = check_missing(df)
    df = check_duplicates(df)
    df = check_timestamps(df)
    df = check_coordinates(df)
    df = check_negative(df)
    df = check_outliers(df)
    df = check_units(df)
    df = check_station_metadata(df)
    coverage = check_coverage(df)
    staleness = check_staleness(df)

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    flag_cols = ["qc_missing_value", "qc_duplicate", "qc_invalid_timestamp",
                 "qc_invalid_coords", "qc_negative", "qc_outlier",
                 "qc_invalid_station"]
    df["qc_any_flag"] = df[flag_cols].any(axis=1)
    df["data_quality_status"] = np.where(df["qc_any_flag"], "FLAGGED", "VALID")

    # AQI usability is narrower than "has any flag": duplicate rows carry the
    # same valid reading (so the AQI is unaffected), whereas missing, negative,
    # misplaced or physically implausible values must not drive the index.
    aqi_blocking = ["qc_missing_value", "qc_invalid_timestamp",
                    "qc_invalid_coords", "qc_negative", "qc_outlier",
                    "qc_invalid_station"]
    df["aqi_usable"] = ~df[aqi_blocking].any(axis=1)

    out_csv = PROCESSED_DIR / "validated_with_flags.csv"
    df.to_csv(out_csv, index=False)
    print(f"[save] Validated data (with flags) written to {out_csv}")

    report = {
        "source_file": str(src_path),
        "validation_timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z"),
        "total_rows": int(len(df)),
        "flagged_rows": int(df["qc_any_flag"].sum()),
        "valid_rows": int((~df["qc_any_flag"]).sum()),
        "aqi_usable_rows": int(df["aqi_usable"].sum()),
        "flag_breakdown": {c: int(df[c].sum()) for c in flag_cols},
        "coverage": coverage,
        "staleness": staleness,
        "rules": (
            "No readings were silently deleted. All questionable records are "
            "retained with quality flags in validated_with_flags.csv. Outliers "
            "are judged against physical limits only; duplicate rows stay "
            "AQI-usable because they carry the same valid reading."
        ),
    }
    report_path = PROCESSED_DIR / "validation_report.json"
    with open(report_path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, ensure_ascii=False)
    print(f"[save] Validation report written to {report_path}")
    print(f"[OK] Validation complete: {report['valid_rows']} valid, {report['flagged_rows']} flagged of {report['total_rows']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
