"""
services/aqi_calculator.py
==========================
CPCB National Air Quality Index methodology.

This module is intentionally stricter than a simple "highest pollutant"
calculation. It implements:

* Pollutant-specific sub-indices using the official CPCB health breakpoints.
* Pollutant-specific averaging periods: 24 hours for PM10, PM2.5, NO2, SO2,
  NH3 and Pb; 8 hours for CO and O3.
* The CPCB data-sufficiency rule: an overall AQI is only produced when at
  least three pollutants are available and at least one of them is PM2.5 or
  PM10. A sub-index is only used for the overall AQI when its averaging
  period is satisfied (at least 16 hours of data for a 24-hour average and
  the configured minimum for an 8-hour average).
* The "worst valid sub-index" rule.
* A clear distinction between:
    - an officially reported AQI (only when the provider supplies one),
    - an independently calculated CPCB AQI (sufficient data), and
    - insufficient data (sub-indices are still exposed for information).

The data.gov.in feed used by this project does not include an official AQI
field. Consequently most live snapshots will report ``insufficient_data``
until the backend has accumulated enough hourly observations to calculate
the required rolling averages. No synthetic AQI is created.
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from app.core.config import LIVE_CO_UNIT

# ---------------------------------------------------------------------------
# Pollutant metadata
# ---------------------------------------------------------------------------

# (aqi_low, aqi_high, conc_low, conc_high, category)
# Concentration edges are contiguous so continuous measurements always fall
# in exactly one bracket. The published CPCB tables use integer edges; using
# those literally leaves gaps for values such as PM2.5 = 30.5.
BREAKPOINTS: Dict[str, List[Tuple[int, int, float, float, str]]] = {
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

AQI_CATEGORIES: List[Tuple[int, int, str]] = [
    (0, 50, "Good"),
    (51, 100, "Satisfactory"),
    (101, 200, "Moderate"),
    (201, 300, "Poor"),
    (301, 400, "Very Poor"),
    (401, 500, "Severe"),
]

PRIMARY_POLLUTANTS = {"PM2.5", "PM10"}
AQI_MAX = 500.0

# Source unit map. CO's unit is deliberately not asserted by default; see
# LIVE_CO_UNIT_CONFIRMED in app.core.config.
POLLUTANT_UNITS: Dict[str, str] = {
    "PM2.5": "µg/m³",
    "PM10": "µg/m³",
    "NO2": "µg/m³",
    "SO2": "µg/m³",
    "CO": "mg/m³",
    "O3": "µg/m³",
    "NH3": "µg/m³",
    "Pb": "µg/m³",
}

AVERAGING_HOURS: Dict[str, int] = {
    "PM2.5": 24,
    "PM10": 24,
    "NO2": 24,
    "SO2": 24,
    "NH3": 24,
    "Pb": 24,
    "CO": 8,
    "O3": 8,
}

# Physical plausibility bounds in the source unit. Values outside these are
# retained for auditability but excluded from sub-index calculations.
PHYSICAL_MAX: Dict[str, float] = {
    "PM2.5": 500.0,
    "PM10": 600.0,
    "NO2": 400.0,
    "SO2": 600.0,
    "CO": 100.0,
    "O3": 800.0,
    "NH3": 1000.0,
    "Pb": 10.0,
}

POLLUTANT_NAMES: Dict[str, str] = {
    "PM2.5": "PM2.5",
    "PM10": "PM10",
    "NO2": "Nitrogen dioxide (NO₂)",
    "SO2": "Sulphur dioxide (SO₂)",
    "CO": "Carbon monoxide (CO)",
    "O3": "Ozone (O₃)",
    "NH3": "Ammonia (NH₃)",
    "Pb": "Lead (Pb)",
}


def _finite_number(value: Any) -> Optional[float]:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def category_for_aqi(aqi: Optional[float]) -> Optional[str]:
    """Return the CPCB category for an AQI value."""
    value = _finite_number(aqi)
    if value is None:
        return None
    for _low, high, category in AQI_CATEGORIES:
        if value <= high:
            return category
    return "Severe"


def compute_sub_index(pollutant: str, concentration: Any) -> Optional[Dict[str, Any]]:
    """Compute one CPCB pollutant sub-index.

    Returns ``None`` when the pollutant is unknown or the concentration is
    missing, negative or non-numeric. Values above the top breakpoint are
    still classified as "Severe"; the sub-index is capped at 500 (the top of
    the official CPCB scale) and ``exceeds_scale`` is set.
    """
    value = _finite_number(concentration)
    if value is None or value < 0:
        return None
    breakpoints = BREAKPOINTS.get(pollutant)
    if not breakpoints:
        return None

    for index_low, index_high, conc_low, conc_high, category in breakpoints:
        if conc_low <= value <= conc_high:
            if conc_high == conc_low:
                sub_index = float(index_low)
            else:
                sub_index = (
                    ((index_high - index_low) / (conc_high - conc_low))
                    * (value - conc_low)
                    + index_low
                )
            return {
                "pollutant": pollutant,
                "concentration": round(value, 4),
                "sub_index": round(min(sub_index, AQI_MAX), 2),
                "category": category,
                "exceeds_scale": sub_index > AQI_MAX,
                "breakpoint": {
                    "aqi_low": index_low,
                    "aqi_high": index_high,
                    "concentration_low": conc_low,
                    "concentration_high": conc_high,
                },
            }

    # Above the final bracket: extrapolate then cap at 500.
    index_low, index_high, conc_low, conc_high, category = breakpoints[-1]
    if conc_high == conc_low:
        sub_index = float(index_high)
    else:
        slope = (index_high - index_low) / (conc_high - conc_low)
        sub_index = index_high + slope * (value - conc_high)
    return {
        "pollutant": pollutant,
        "concentration": round(value, 4),
        "sub_index": round(min(float(sub_index), AQI_MAX), 2),
        "category": category,
        "exceeds_scale": True,
        "breakpoint": {
            "aqi_low": index_low,
            "aqi_high": index_high,
            "concentration_low": conc_low,
            "concentration_high": conc_high,
        },
    }


@dataclass
class RollingAverage:
    average: Optional[float]
    hours_available: int
    complete: bool
    window_hours: int
    minimum_hours: int
    points_used: int
    oldest_used: Optional[datetime] = None
    newest_used: Optional[datetime] = None

    def as_dict(self) -> Dict[str, Any]:
        return {
            "average": round(self.average, 4) if self.average is not None else None,
            "hours_available": self.hours_available,
            "complete": self.complete,
            "window_hours": self.window_hours,
            "minimum_hours": self.minimum_hours,
            "points_used": self.points_used,
            "oldest_used": self.oldest_used.isoformat() if self.oldest_used else None,
            "newest_used": self.newest_used.isoformat() if self.newest_used else None,
        }


def _coerce_datetime(value: Any) -> Optional[datetime]:
    if value is None:
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        try:
            text = str(value).strip().replace("Z", "+00:00")
            dt = datetime.fromisoformat(text)
        except (TypeError, ValueError):
            return None
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def compute_rolling_average(
    points: Optional[Sequence[Dict[str, Any]]],
    window_hours: int,
    minimum_hours: int,
    reference_time: Optional[datetime] = None,
) -> RollingAverage:
    """Compute a deduplicated hourly rolling average.

    ``points`` items may contain ``timestamp``/``observed_at`` and ``value``.
    Multiple observations in the same clock-hour are averaged together so a
    station that reports several times per hour is not counted repeatedly.
    """
    reference = _coerce_datetime(reference_time)
    usable: List[Tuple[datetime, float]] = []
    for point in points or []:
        timestamp = _coerce_datetime(
            point.get("timestamp") or point.get("observed_at")
        )
        value = _finite_number(point.get("value", point.get("pollutant_value")))
        if timestamp is None or value is None or value < 0:
            continue
        usable.append((timestamp, value))

    if not usable:
        return RollingAverage(
            average=None,
            hours_available=0,
            complete=False,
            window_hours=window_hours,
            minimum_hours=minimum_hours,
            points_used=0,
        )

    if reference is None:
        reference = max(ts for ts, _ in usable)

    start = reference - timedelta(hours=window_hours)
    # Allow a small tolerance for the source's reported timestamp.
    end = reference + timedelta(minutes=5)

    buckets: Dict[datetime, List[float]] = defaultdict(list)
    for timestamp, value in usable:
        if start < timestamp <= end:
            bucket = timestamp.replace(minute=0, second=0, microsecond=0)
            buckets[bucket].append(value)

    if not buckets:
        return RollingAverage(
            average=None,
            hours_available=0,
            complete=False,
            window_hours=window_hours,
            minimum_hours=minimum_hours,
            points_used=0,
        )

    bucket_averages = [sum(values) / len(values) for values in buckets.values()]
    average = sum(bucket_averages) / len(bucket_averages)
    ordered_buckets = sorted(buckets)
    return RollingAverage(
        average=average,
        hours_available=len(buckets),
        complete=len(buckets) >= minimum_hours,
        window_hours=window_hours,
        minimum_hours=minimum_hours,
        points_used=sum(len(values) for values in buckets.values()),
        oldest_used=ordered_buckets[0],
        newest_used=ordered_buckets[-1],
    )


def validate_concentration(
    pollutant: str,
    value: Any,
    *,
    co_unit_confirmed: bool = False,
) -> Dict[str, Any]:
    """Validate one concentration for display and AQI use."""
    number = _finite_number(value)
    meta_known = pollutant in BREAKPOINTS
    if number is None:
        return {
            "valid": False,
            "included_in_aqi": False,
            "reason": "Reading is missing or not numeric.",
            "unit_confirmed": pollutant != "CO" or co_unit_confirmed,
        }
    if number < 0:
        return {
            "valid": False,
            "included_in_aqi": False,
            "reason": "Negative concentration is not physically valid.",
            "unit_confirmed": pollutant != "CO" or co_unit_confirmed,
        }
    if not meta_known:
        return {
            "valid": False,
            "included_in_aqi": False,
            "reason": "Unknown pollutant; no CPCB breakpoint is available.",
            "unit_confirmed": False,
        }
    hard_max = PHYSICAL_MAX.get(pollutant)
    if hard_max is not None and number > hard_max:
        return {
            "valid": False,
            "included_in_aqi": False,
            "reason": (
                f"Reading exceeds the physical plausibility limit "
                f"({hard_max:g} {POLLUTANT_UNITS.get(pollutant, '')})."
            ),
            "unit_confirmed": pollutant != "CO" or co_unit_confirmed,
        }
    if pollutant == "CO" and not co_unit_confirmed:
        return {
            "valid": True,
            "included_in_aqi": False,
            "reason": (
                "CO is displayed but excluded from the AQI because the source "
                "does not declare its unit."
            ),
            "unit_confirmed": False,
        }
    return {
        "valid": True,
        "included_in_aqi": True,
        "reason": None,
        "unit_confirmed": True,
    }


def calculate_station_aqi(
    readings: Iterable[Dict[str, Any]],
    *,
    history: Optional[Dict[str, Sequence[Dict[str, Any]]]] = None,
    reference_time: Optional[datetime] = None,
    official_aqi: Any = None,
    co_unit_confirmed: bool = False,
    source_average_is_required_period: bool = False,
    min_24h_hours: int = 16,
    min_8h_hours: int = 6,
) -> Dict[str, Any]:
    """Calculate a station's CPCB AQI result.

    ``readings`` items are expected to contain:
      pollutant, value, min_value, max_value, unit, observed_at, quality_note

    ``history`` maps pollutant -> sequence of {timestamp, value} points from
    the stored observation history. It is used to compute official averaging
    periods. All results are JSON-serialisable.
    """
    history = history or {}
    reference = _coerce_datetime(reference_time)
    reading_rows: List[Dict[str, Any]] = []
    sub_indices: List[Dict[str, Any]] = []
    aqi_candidates: List[Dict[str, Any]] = []
    reasons: List[str] = []

    for reading in readings:
        pollutant = str(reading.get("pollutant") or "").strip()
        if not pollutant:
            continue
        observed_at = _coerce_datetime(reading.get("observed_at"))
        if reference is None and observed_at is not None:
            reference = observed_at

        value = _finite_number(reading.get("value"))
        validation = validate_concentration(
            pollutant, value, co_unit_confirmed=co_unit_confirmed
        )
        averaging_hours = AVERAGING_HOURS.get(pollutant, 24)
        minimum_hours = min_8h_hours if averaging_hours == 8 else min_24h_hours

        included = bool(validation["included_in_aqi"])

        rolling = compute_rolling_average(
            history.get(pollutant),
            averaging_hours,
            minimum_hours,
            reference_time=reference or observed_at,
        )

        # A pollutant that cannot enter the AQI (for example CO with an
        # unconfirmed source unit) must not show a sub-index either. Applying
        # CPCB mg/m3 breakpoints to a value whose unit is unknown would invent
        # a meaningless index, so the raw reading is shown without one.
        if included:
            source_sub_index = compute_sub_index(pollutant, value)
            rolling_sub_index = (
                compute_sub_index(pollutant, rolling.average)
                if rolling.complete
                else None
            )
        else:
            source_sub_index = None
            rolling_sub_index = None

        if rolling_sub_index is not None:
            sub_index = rolling_sub_index
            sub_index_source = "rolling_average"
        elif source_average_is_required_period and source_sub_index is not None:
            sub_index = source_sub_index
            sub_index_source = "provider_average_declared_period"
        elif source_sub_index is not None:
            sub_index = source_sub_index
            sub_index_source = "provider_average_indicative"
        else:
            sub_index = None
            sub_index_source = None

        averaging_satisfied = bool(rolling.complete) or bool(
            source_average_is_required_period and source_sub_index is not None
        )
        row = {
            "pollutant": pollutant,
            "display_name": POLLUTANT_NAMES.get(pollutant, pollutant),
            "value": round(value, 4) if value is not None else None,
            "min_value": round(_finite_number(reading.get("min_value")), 4)
            if _finite_number(reading.get("min_value")) is not None
            else None,
            "max_value": round(_finite_number(reading.get("max_value")), 4)
            if _finite_number(reading.get("max_value")) is not None
            else None,
            "unit": reading.get("unit")
            or (LIVE_CO_UNIT if pollutant == "CO" else None)
            or POLLUTANT_UNITS.get(pollutant, ""),
            "observed_at": observed_at.isoformat() if observed_at else None,
            "sub_index": sub_index["sub_index"] if sub_index else None,
            "sub_index_category": sub_index["category"] if sub_index else None,
            "sub_index_source": sub_index_source,
            "sub_index_indicative": source_sub_index["sub_index"]
            if source_sub_index
            else None,
            "sub_index_indicative_category": source_sub_index["category"]
            if source_sub_index
            else None,
            "averaging_period_hours": averaging_hours,
            "averaging_period_satisfied": averaging_satisfied,
            "averaging_hours_available": rolling.hours_available,
            "averaging_minimum_hours": minimum_hours,
            "averaging": rolling.as_dict(),
            "included_in_aqi": included,
            "valid": bool(validation["valid"]),
            "quality_note": reading.get("quality_note") or validation["reason"],
            "is_primary": pollutant in PRIMARY_POLLUTANTS,
            "exceeds_scale": bool(sub_index and sub_index.get("exceeds_scale")),
        }

        if validation["reason"] and not row["quality_note"]:
            row["quality_note"] = validation["reason"]
        if not rolling.complete and source_sub_index is not None:
            row["quality_note"] = (
                row["quality_note"]
                or f"Provider average shown; {averaging_hours}-hour averaging "
                f"period needs {minimum_hours} hours of stored data "
                f"({rolling.hours_available} available)."
            )

        reading_rows.append(row)
        if sub_index is not None:
            sub_indices.append(
                {
                    "pollutant": pollutant,
                    "sub_index": sub_index["sub_index"],
                    "category": sub_index["category"],
                    "concentration": sub_index["concentration"],
                    "unit": row["unit"],
                    "source": sub_index_source,
                    "averaging_period_satisfied": averaging_satisfied,
                }
            )
        if included and sub_index is not None and averaging_satisfied:
            aqi_candidates.append(
                {
                    "pollutant": pollutant,
                    "sub_index": sub_index["sub_index"],
                    "category": sub_index["category"],
                    "concentration": sub_index["concentration"],
                    "unit": row["unit"],
                }
            )

    if reference is None:
        reference = datetime.now(timezone.utc).replace(tzinfo=None)

    available_subindices = [row for row in reading_rows if row["sub_index"] is not None]
    primary_available = any(row["is_primary"] for row in available_subindices)
    candidates_primary = any(row["pollutant"] in PRIMARY_POLLUTANTS for row in aqi_candidates)
    enough_pollutants = len(aqi_candidates) >= 3
    enough_for_aqi = bool(enough_pollutants and candidates_primary)

    if not available_subindices:
        reasons.append("No pollutant sub-index could be calculated.")
    if not enough_pollutants:
        reasons.append(
            f"CPCB requires at least 3 pollutants with satisfied averaging "
            f"periods; {len(aqi_candidates)} available."
        )
    if not candidates_primary:
        reasons.append("CPCB requires PM2.5 or PM10 among the AQI pollutants.")
    if available_subindices and not any(
        row["averaging_period_satisfied"] for row in available_subindices
    ):
        reasons.append(
            "The required 24-hour / 8-hour averaging period is not yet available "
            "from stored observations."
        )

    calculated = None
    calculated_category = None
    dominant = None
    if enough_for_aqi and aqi_candidates:
        worst = max(aqi_candidates, key=lambda item: item["sub_index"])
        calculated = round(min(float(worst["sub_index"]), AQI_MAX))
        calculated_category = category_for_aqi(calculated)
        dominant = worst["pollutant"]

    official_value = _finite_number(official_aqi)
    official_category = None
    if official_value is not None and official_value >= 0:
        official_value = round(min(float(official_value), AQI_MAX))
        official_category = category_for_aqi(official_value)

    indicative = None
    indicative_category = None
    indicative_pollutant = None
    if available_subindices:
        worst_indicative = max(
            available_subindices, key=lambda item: item["sub_index"]
        )
        indicative = worst_indicative["sub_index"]
        indicative_category = worst_indicative["sub_index_category"]
        indicative_pollutant = worst_indicative["pollutant"]
        if dominant is None:
            dominant = indicative_pollutant

    if official_value is not None:
        status = "official"
        label = "Official AQI reported by the source"
    elif calculated is not None:
        status = "calculated"
        label = "CPCB AQI calculated from sufficient data"
    elif reading_rows:
        status = "insufficient_data"
        label = "Insufficient data for CPCB AQI"
    else:
        status = "no_data"
        label = "No monitoring data available"

    sufficiency = {
        "n_pollutants_reported": len(reading_rows),
        "n_valid_readings": sum(1 for row in reading_rows if row["valid"]),
        "n_sub_indices": len(available_subindices),
        "n_aqi_sub_indices": len(aqi_candidates),
        "n_aqi_candidates": len(aqi_candidates),
        "has_primary_pollutant": primary_available,
        "minimum_three_pollutants": enough_pollutants,
        "has_primary_aqi_candidate": candidates_primary,
        "averaging_periods_satisfied": any(
            row["averaging_period_satisfied"] for row in reading_rows
        ),
        "official_aqi_available": official_value is not None,
        "minimum_met": enough_for_aqi,
        "required": {
            "minimum_pollutants": 3,
            "primary_pollutant_required": sorted(PRIMARY_POLLUTANTS),
            "averaging_hours_24h": 24,
            "minimum_hours_24h": min_24h_hours,
            "averaging_hours_8h": 8,
            "minimum_hours_8h": min_8h_hours,
        },
        "reasons": reasons,
    }

    return {
        "status": status,
        "label": label,
        "official_aqi": official_value,
        "official_aqi_category": official_category,
        "calculated_aqi": calculated,
        "calculated_aqi_category": calculated_category,
        "indicative_max_sub_index": round(float(indicative), 2)
        if indicative is not None
        else None,
        "indicative_category": indicative_category,
        "indicative_pollutant": indicative_pollutant,
        "dominant_pollutant": dominant,
        "sub_indices": sub_indices,
        "readings": reading_rows,
        "sufficiency": sufficiency,
        "methodology": {
            "name": "CPCB National Air Quality Index",
            "reference": "https://app.cpcbccr.com/ccr_docs/How_AQI_Calculated.pdf",
            "description": (
                "Pollutant sub-indices use CPCB health breakpoints. The overall "
                "AQI is the worst valid sub-index and is only produced when at "
                "least three pollutants (including PM2.5 or PM10) have satisfied "
                "the required averaging period. An indicative maximum sub-index "
                "is exposed separately when the AQI cannot be calculated."
            ),
            "averaging_periods": {
                "24_hours": ["PM2.5", "PM10", "NO2", "SO2", "NH3", "Pb"],
                "8_hours": ["CO", "O3"],
            },
            "aqi_capped_at": AQI_MAX,
            "co_unit_confirmed": co_unit_confirmed,
            "co_unit": LIVE_CO_UNIT,
            "source_average_is_required_period": source_average_is_required_period,
            "official_aqi_in_source_feed": False,
        },
    }
