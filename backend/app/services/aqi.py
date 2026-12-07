"""
services/aqi.py
===============
CPCB National AQI calculation service.

Implements the official CPCB methodology (How_AQI_Calculated.pdf /
About_AQI.pdf):
  - Sub-index per pollutant via linear interpolation within health breakpoints.
  - Averaging: 24-hrly for PM10, PM2.5, NO2, SO2, NH3, Pb; 8-hrly for CO, O3.
  - Overall AQI = worst (highest) valid sub-index, capped at 500 (the top of
    the official CPCB scale). Anything above 500 is still labelled "Severe".
  - Overall AQI requires >= 3 pollutants including PM2.5 or PM10, and >= 16
    hours of data.

CO unit note
------------
The CPCB breakpoints for CO are expressed in mg/m3, while every other
pollutant is in ug/m3. The data.gov.in feed does not declare a unit for its CO
column, and the raw values (roughly 1-151) cannot be reconciled with either
interpretation: as mg/m3 they would make CO the dominant pollutant at almost
every station (implausible and inconsistent with CPCB's published station
AQIs), while as ug/m3 they are an order of magnitude below realistic urban
concentrations.

Because the true unit is unconfirmed, CO is deliberately EXCLUDED from the
computed sub-index/AQI (matching the precautionary recommendation from
independent data consumers). Its raw readings are still stored and exposed;
``unit`` is reported as "unconfirmed". Re-enable CO here once the source unit
is verified.
"""

from typing import Dict, List, Optional, Tuple

# (aqi_low, aqi_high, conc_low, conc_high, category)
#
# The concentration ranges are deliberately contiguous (the low edge of each
# bracket equals the high edge of the previous one). The CPCB tables are often
# published as integers (0-30, 31-60, ...); using those literal edges with
# continuous measurements leaves gaps, so a value such as PM2.5 = 30.5 would
# match no bracket and be extrapolated from the Severe bracket. Keeping the
# edges contiguous gives the correct interpolated sub-index for every value.
AQI_BREAKPOINTS: Dict[str, List[Tuple[int, int, float, float, str]]] = {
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

AQI_CATEGORIES = [
    (0, 50, "Good"),
    (51, 100, "Satisfactory"),
    (101, 200, "Moderate"),
    (201, 300, "Poor"),
    (301, 400, "Very Poor"),
    (401, 500, "Severe"),
]

PRIMARY_POLLUTANTS = {"PM2.5", "PM10"}

# Pollutants whose source unit is unconfirmed and which must not drive the AQI.
# See the "CO unit note" in the module docstring.
AQI_EXCLUDED_POLLUTANTS = {"CO"}
AQI_MAX = 500.0


def sub_index(pollutant: str, concentration):
    """Return (sub_index, category) for a concentration, or (None, None).

    ``concentration`` is expected in ug/m3 except for the breakpoint table's
    own CO unit, but CO is excluded entirely because the feed does not declare
    its unit.
    """
    if concentration is None or concentration != concentration:  # NaN check
        return None, None
    try:
        concentration = float(concentration)
    except (TypeError, ValueError):
        return None, None
    if concentration < 0:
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
    # Above the Severe bracket: extrapolate, then cap at the top of the
    # official 0-500 scale. CPCB has no category above "Severe", so values
    # beyond 500 are reported as Severe rather than a non-standard "Severe+".
    ilow, ihigh, clow, chigh, cat = bps[-1]
    if chigh == clow:
        return float(ihigh), cat
    slope = (ihigh - ilow) / (chigh - clow)
    si = ihigh + slope * (concentration - chigh)
    return round(min(float(si), AQI_MAX), 2), cat


def category_for_aqi(aqi: float) -> str:
    if aqi is None:
        return "Not available"
    for _low, high, cat in AQI_CATEGORIES:
        if aqi <= high:
            return cat
    return "Severe"


def compute_overall_aqi(subindices: Dict[str, Tuple[float, str]],
                        n_pollutants: int,
                        has_primary: bool,
                        enough_hours: bool) -> Tuple[Optional[float], Optional[str], bool]:
    """Compute overall AQI per CPCB data-sufficiency rules.

    Returns (overall_aqi, category, sufficient).
    """
    sufficient = bool(n_pollutants >= 3 and has_primary and enough_hours)
    if not sufficient or not subindices:
        return None, None, sufficient
    worst_pol, (si, cat) = max(subindices.items(), key=lambda kv: kv[1][0])
    return si, cat, sufficient


def aqi_category_label(aqi: Optional[float]) -> str:
    if aqi is None:
        return "Not available"
    if aqi <= 50:
        return "Good"
    if aqi <= 100:
        return "Satisfactory"
    if aqi <= 200:
        return "Moderate"
    if aqi <= 300:
        return "Poor"
    if aqi <= 400:
        return "Very Poor"
    return "Severe"
