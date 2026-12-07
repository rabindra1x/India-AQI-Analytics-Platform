"""
transform_dataset.py
====================
Phase 1 - Data Acquisition / Transformation

Standardized analytical schema and pollutant sub-indices / indicative AQI
using the official CPCB National AQI methodology.

CPCB rules:
  - Sub-index uses 24-hrly average (8-hrly for CO and O3).
  - Overall AQI = worst (highest) valid sub-index.
  - Official overall AQI requires >= 3 pollutants, one of which is PM2.5 or
    PM10, and >= 16 hours of data.
  - This source is a single live snapshot, so the 16-hour rule can never be
    satisfied. The worst sub-index is therefore stored as an *indicative* AQI,
    and `aqi_data_sufficient` remains False to make that limitation explicit.
  - Sub-indices are computed even when the overall AQI is unavailable.
  - Readings that are missing, negative, misplaced or physically implausible
    are retained in the output but excluded from the sub-index / AQI
    calculation, so a single bad reading cannot drive the station's index.
    Duplicate rows stay usable (they carry the same valid reading).
  - CO unit: the data.gov.in feed does not declare a unit. Treating the raw
    values as mg/m3 makes CO dominate every station (implausible), while
    treating them as ug/m3 makes them an order of magnitude too low. Since the
    unit is unconfirmed, CO is excluded from the sub-index/AQI. Its raw
    readings are retained with unit "unconfirmed".

Outputs:
  data/processed/india_air_quality.csv
  data/processed/monitoring_stations.csv
  data/processed/state_summary.csv
  data/processed/city_summary.csv
  data/metadata/data_dictionary.json
"""

import sys
import json
import glob
import uuid
import datetime as dt
import pandas as pd
import numpy as np
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = ROOT / "data" / "processed"
METADATA_DIR = ROOT / "data" / "metadata"

# Official CPCB National AQI breakpoints
# (aqi_low, aqi_high, conc_low, conc_high, category)
# Units: ug/m3 for all pollutants; CO breakpoints are in mg/m3. CO is excluded
# from the computed AQI until the feed's CO unit is confirmed (see docstring).
# 24-hrly avg except CO, O3.
#
# Concentration edges are contiguous (low edge == previous high edge). The
# published tables use integer edges (0-30, 31-60, ...); those leave gaps for
# continuous measurements, so e.g. PM2.5 = 30.5 would match no bracket and be
# extrapolated from the Severe bracket. Contiguous edges interpolate correctly.
AQI_BREAKPOINTS = {
    "PM2.5": [
        (0, 50, 0, 30, "Good"),
        (51, 100, 30, 60, "Satisfactory"),
        (101, 200, 60, 90, "Moderate"),
        (201, 300, 90, 120, "Poor"),
        (301, 400, 120, 250, "Very Poor"),
        (401, 500, 250, 500, "Severe"),
    ],
    "PM10": [
        (0, 50, 0, 50, "Good"),
        (51, 100, 50, 100, "Satisfactory"),
        (101, 200, 100, 250, "Moderate"),
        (201, 300, 250, 350, "Poor"),
        (301, 400, 350, 430, "Very Poor"),
        (401, 500, 430, 800, "Severe"),
    ],
    "NO2": [
        (0, 50, 0, 40, "Good"),
        (51, 100, 40, 80, "Satisfactory"),
        (101, 200, 80, 180, "Moderate"),
        (201, 300, 180, 280, "Poor"),
        (301, 400, 280, 400, "Very Poor"),
        (401, 500, 400, 1000, "Severe"),
    ],
    "SO2": [
        (0, 50, 0, 40, "Good"),
        (51, 100, 40, 80, "Satisfactory"),
        (101, 200, 80, 380, "Moderate"),
        (201, 300, 380, 800, "Poor"),
        (301, 400, 800, 1600, "Very Poor"),
        (401, 500, 1600, 3000, "Severe"),
    ],
    "CO": [
        (0, 50, 0, 1.0, "Good"),
        (51, 100, 1.0, 2.0, "Satisfactory"),
        (101, 200, 2.0, 10, "Moderate"),
        (201, 300, 10, 17, "Poor"),
        (301, 400, 17, 34, "Very Poor"),
        (401, 500, 34, 100, "Severe"),
    ],
    "O3": [
        (0, 50, 0, 50, "Good"),
        (51, 100, 50, 100, "Satisfactory"),
        (101, 200, 100, 168, "Moderate"),
        (201, 300, 168, 208, "Poor"),
        (301, 400, 208, 748, "Very Poor"),
        (401, 500, 748, 2000, "Severe"),
    ],
    "NH3": [
        (0, 50, 0, 200, "Good"),
        (51, 100, 200, 400, "Satisfactory"),
        (101, 200, 400, 800, "Moderate"),
        (201, 300, 800, 1200, "Poor"),
        (301, 400, 1200, 1800, "Very Poor"),
        (401, 500, 1800, 4000, "Severe"),
    ],
    "Pb": [
        (0, 50, 0, 0.5, "Good"),
        (51, 100, 0.5, 1.0, "Satisfactory"),
        (101, 200, 1.0, 1.5, "Moderate"),
        (201, 300, 1.5, 2.0, "Poor"),
        (301, 400, 2.0, 3.5, "Very Poor"),
        (401, 500, 3.5, 10, "Severe"),
    ],
}


# Pollutants whose source unit is unconfirmed and which must not drive the
# AQI. CO's breakpoint is the only one expressed in mg/m3, and the feed does
# not declare a unit for it, so it is excluded rather than guessed.
AQI_EXCLUDED_POLLUTANTS = {"CO"}
AQI_MAX = 500.0


def sub_index(pollutant, concentration):
    """Calculate CPCB sub-index for a single pollutant concentration.

    Concentration is in ug/m3. CO is excluded because its source unit is
    unconfirmed (see the module docstring).
    """
    if concentration is None or pd.isna(concentration) or concentration < 0:
        return None, None
    if pollutant in AQI_EXCLUDED_POLLUTANTS:
        return None, None
    bps = AQI_BREAKPOINTS.get(pollutant)
    if not bps:
        return None, None
    for (ilow, ihigh, clow, chigh, cat) in bps:
        if clow <= concentration <= chigh:
            if chigh == clow:
                return float(ilow), cat
            si = ((ihigh - ilow) / (chigh - clow)) * (concentration - clow) + ilow
            return round(float(si), 2), cat
    ilow, ihigh, clow, chigh, cat = bps[-1]
    if chigh == clow:
        return float(ihigh), cat
    slope = (ihigh - ilow) / (chigh - clow)
    si = ihigh + slope * (concentration - chigh)
    # CPCB's scale tops out at 500 and there is no category above "Severe".
    return round(min(float(si), AQI_MAX), 2), cat


def compute_row_aqi(group):
    """Compute sub-indices and an indicative overall AQI for one station.

    The CPCB National AQI is the worst valid sub-index and officially requires
    >=16 hours of data. This dataset is a single live snapshot, so that rule
    can never be satisfied. We still report the worst sub-index as an
    *indicative* AQI (otherwise every station would show "not available"),
    while ``aqi_data_sufficient`` stays ``False`` to make the limitation
    explicit in the API/UI.

    Readings that are missing, negative, misplaced or physically implausible
    (``aqi_usable == False``) are kept in the dataset but excluded from the
    index. Duplicate rows remain usable because they carry the same valid
    reading.
    """
    if "aqi_usable" in group.columns:
        usable = group[group["aqi_usable"].fillna(True).astype(bool)]
    elif "data_quality_status" in group.columns:
        usable = group[group["data_quality_status"].fillna("VALID") == "VALID"]
    else:
        usable = group
    subindices = {}
    present = set()
    for _, row in usable.iterrows():
        pol = row["pollutant"]
        conc = row["avg_value"]
        si, cat = sub_index(pol, conc)
        if si is not None:
            subindices[pol] = {"sub_index": si, "category": cat}
            present.add(pol)
    has_primary = bool(present & PRIMARY_POLLUTANTS)
    enough_pollutants = len(present) >= 3
    enough_hours = False  # single snapshot cannot satisfy the 16-hour rule
    overall_aqi = None
    overall_category = None
    if subindices and has_primary:
        worst = max(subindices.items(), key=lambda kv: kv[1]["sub_index"])
        overall_aqi = worst[1]["sub_index"]
        overall_category = worst[1]["category"]
    return pd.Series({
        "subindices_json": json.dumps(subindices, ensure_ascii=False),
        "pollutants_present": ",".join(sorted(present)),
        "n_pollutants": len(present),
        "has_primary_pollutant": has_primary,
        "aqi_data_sufficient": bool(enough_pollutants and has_primary and enough_hours),
        "overall_aqi": overall_aqi,
        "overall_aqi_category": overall_category,
    })
POLLUTANT_UNITS = {
    "PM2.5": "µg/m³", "PM10": "µg/m³", "NO2": "µg/m³", "SO2": "µg/m³",
    # The data.gov.in feed does not declare a CO unit; do not assert one.
    "CO": "unconfirmed", "O3": "µg/m³", "NH3": "µg/m³", "Pb": "µg/m³",
}

PRIMARY_POLLUTANTS = {"PM2.5", "PM10"}
RETRIEVAL_TS = dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")
IST_OFFSET = dt.timedelta(hours=5, minutes=30)

def _as_bool(value, default=True):
    """Best-effort CSV boolean parsing (keeps pandas NaN/NA out of the flag)."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return default
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    text = str(value).strip().lower()
    if text in {"true", "1", "yes", "y"}:
        return True
    if text in {"false", "0", "no", "n"}:
        return False
    return default


def load_clean():
    files = sorted(glob.glob(str(PROCESSED_DIR / "india_air_quality_clean.csv")))
    if not files:
        raise FileNotFoundError(f"No clean CSV found in {PROCESSED_DIR}")
    path = files[-1]
    print(f"[transform] Loading clean file: {path}")
    df = pd.read_csv(path, parse_dates=["timestamp_utc"])
    print(f"[transform] Loaded {len(df)} rows")
    return df, path


def build_standard_schema(df):
    rows = []
    for _, r in df.iterrows():
        obs_id = str(uuid.uuid4())
        rows.append({
            "observation_id": obs_id,
            "timestamp": r["timestamp_utc"],
            "country": r.get("country", "India"),
            "state": r["state"],
            "city": r["city"],
            "station_name": r["station"],
            "station_id": r["station"],
            "latitude": r["latitude"],
            "longitude": r["longitude"],
            "pollutant": r["pollutant"],
            "pollutant_value": r["avg_value"],
            "unit": r.get("unit", POLLUTANT_UNITS.get(r["pollutant"], "")),
            "reported_aqi": None,
            "data_source": "CPCB via data.gov.in (Real time AQI)",
            "retrieval_timestamp": RETRIEVAL_TS,
            "data_quality_status": r.get("data_quality_status", "FLAGGED"),
            "aqi_usable": _as_bool(r.get("aqi_usable"), True),
        })
    out = pd.DataFrame(rows)
    aqi_parts = []
    for station, group in df.groupby("station"):
        aqi_row = compute_row_aqi(group)
        aqi_row["station"] = station
        aqi_parts.append(aqi_row)
    aqi_df = pd.DataFrame(aqi_parts)
    out = out.merge(aqi_df[["station", "overall_aqi", "overall_aqi_category",
                            "aqi_data_sufficient", "subindices_json",
                            "pollutants_present", "n_pollutants"]],
                    left_on="station_name", right_on="station", how="left")
    out = out.drop(columns=["station"])
    return out


def build_station_registry(df):
    reg = df.groupby("station").agg(
        station_name=("station", "first"),
        state=("state", "first"),
        city=("city", "first"),
        latitude=("latitude", "first"),
        longitude=("longitude", "first"),
        n_pollutants_reported=("pollutant", "nunique"),
        last_update=("last_update", "first"),
    ).reset_index()
    reg["station_id"] = reg["station"]
    return reg[["station_id", "station_name", "state", "city", "latitude",
                "longitude", "n_pollutants_reported", "last_update"]]

def build_state_summary(df):
    records = []
    for state, g in df.groupby("state"):
        rec = {"state": state,
               "n_stations": int(g["station"].nunique()),
               "n_cities": int(g["city"].nunique()),
               "n_records": int(len(g))}
        for pol in ["PM2.5", "PM10", "NO2", "SO2", "CO", "O3", "NH3"]:
            # Use the normalized pollutant name (OZONE -> O3), not the raw id.
            sub = g[g["pollutant"] == pol]["avg_value"].dropna()
            rec[pol + "_avg"] = round(float(sub.mean()), 2) if len(sub) else np.nan
            rec[pol + "_n"] = int(len(sub))
        records.append(rec)
    return pd.DataFrame(records)


def build_city_summary(df):
    records = []
    for (state, city), g in df.groupby(["state", "city"]):
        rec = {"state": state, "city": city,
               "n_stations": int(g["station"].nunique()),
               "n_records": int(len(g))}
        for pol in ["PM2.5", "PM10", "NO2", "SO2", "CO", "O3", "NH3"]:
            sub = g[g["pollutant"] == pol]["avg_value"].dropna()
            rec[pol + "_avg"] = round(float(sub.mean()), 2) if len(sub) else np.nan
            rec[pol + "_n"] = int(len(sub))
        records.append(rec)
    return pd.DataFrame(records)


def write_data_dictionary():
    dictionary = {
        "dataset": "india_air_quality.csv",
        "description": "Standardized CPCB air-quality observations (live snapshot)",
        "source": "Central Pollution Control Board via Open Government Data Platform India (data.gov.in)",
        "retrieval_timestamp_utc": RETRIEVAL_TS,
        "columns": [
            {"name": "observation_id", "type": "string",
             "description": "Unique observation identifier (UUID)"},
            {"name": "timestamp", "type": "datetime_utc",
             "description": "Observation timestamp in UTC"},
            {"name": "country", "type": "string", "description": "Country (India)"},
            {"name": "state", "type": "string", "description": "State / Union Territory"},
            {"name": "city", "type": "string", "description": "City"},
            {"name": "station_name", "type": "string", "description": "Monitoring station name"},
            {"name": "station_id", "type": "string", "description": "Station identifier"},
            {"name": "latitude", "type": "float", "description": "Latitude (degrees)"},
            {"name": "longitude", "type": "float", "description": "Longitude (degrees)"},
            {"name": "pollutant", "type": "string",
             "description": "Pollutant (PM2.5, PM10, NO2, SO2, CO, O3, NH3, Pb)"},
            {"name": "pollutant_value", "type": "float",
             "description": "Measured concentration (average)"},
            {"name": "unit", "type": "string",
             "description": ("Unit of measurement (µg/m³ for every pollutant; "
                             "CO is reported as \"unconfirmed\" because the "
                             "source does not declare a unit)")},
            {"name": "reported_aqi", "type": "float",
             "description": "AQI as reported by source (null if not reported)"},
            {"name": "data_source", "type": "string", "description": "Originating data source"},
            {"name": "retrieval_timestamp", "type": "datetime_utc",
             "description": "When this record was retrieved"},
            {"name": "data_quality_status", "type": "string",
             "description": ("VALID or FLAGGED (see validation report). FLAGGED "
                             "rows are retained in the dataset")},
            {"name": "aqi_usable", "type": "boolean",
             "description": ("False when the reading must not drive the AQI "
                             "(missing, negative, misplaced or physically "
                             "implausible); duplicates remain usable")},
            {"name": "overall_aqi", "type": "float",
             "description": ("Indicative AQI (worst valid sub-index, capped at "
                             "500); the official 16-hour rule cannot be met by a "
                             "single snapshot")},
            {"name": "overall_aqi_category", "type": "string",
             "description": "AQI category"},
            {"name": "aqi_data_sufficient", "type": "boolean",
             "description": "Whether CPCB data-sufficiency rules met"},
            {"name": "subindices_json", "type": "string",
             "description": "Per-pollutant sub-indices as JSON"},
        ],
        "aq_categories": [
            {"aqi": "0-50", "category": "Good"},
            {"aqi": "51-100", "category": "Satisfactory"},
            {"aqi": "101-200", "category": "Moderate"},
            {"aqi": "201-300", "category": "Poor"},
            {"aqi": "301-400", "category": "Very Poor"},
            {"aqi": "401-500", "category": "Severe"},
        ],
        "methodology": ("CPCB National AQI; worst sub-index determines AQI, "
                        "capped at 500 (top of the CPCB scale); >=3 pollutants "
                        "incl PM2.5/PM10; >=16 hrs data. The live snapshot cannot "
                        "satisfy the 16-hour rule, so the stored AQI is indicative "
                        "and aqi_data_sufficient is False. Readings marked "
                        "aqi_usable=False are kept but excluded from the index. "
                        "All concentrations are in "
                        "µg/m³ except CO, whose source unit is unconfirmed; CO is "
                        "therefore excluded from the AQI rather than guessed."),
    }
    METADATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(METADATA_DIR / "data_dictionary.json", "w", encoding="utf-8") as fh:
        json.dump(dictionary, fh, indent=2, ensure_ascii=False)
    print(f"[save] Data dictionary written to {METADATA_DIR / 'data_dictionary.json'}")


def main():
    try:
        df, src_path = load_clean()
    except Exception as exc:
        print(f"[FATAL] {exc!r}")
        return 1
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    METADATA_DIR.mkdir(parents=True, exist_ok=True)
    standard = build_standard_schema(df)
    stations = build_station_registry(df)
    state_sum = build_state_summary(df)
    city_sum = build_city_summary(df)
    standard_path = PROCESSED_DIR / "india_air_quality.csv"
    stations_path = PROCESSED_DIR / "monitoring_stations.csv"
    state_path = PROCESSED_DIR / "state_summary.csv"
    city_path = PROCESSED_DIR / "city_summary.csv"
    standard.to_csv(standard_path, index=False)
    stations.to_csv(stations_path, index=False)
    state_sum.to_csv(state_path, index=False)
    city_sum.to_csv(city_path, index=False)
    write_data_dictionary()
    print(f"[save] {standard_path} ({len(standard)} rows)")
    print(f"[save] {stations_path} ({len(stations)} stations)")
    print(f"[save] {state_path} ({len(state_sum)} states)")
    print(f"[save] {city_path} ({len(city_sum)} cities)")
    print("[OK] Transformation complete.")
    return 0


if __name__ == "__main__":
    sys.exit(main())