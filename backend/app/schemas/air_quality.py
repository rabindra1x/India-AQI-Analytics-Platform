"""
schemas/air_quality.py
======================
Pydantic schemas for API request/response validation.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


# ---------------------------------------------------------------------------
# Observation
# ---------------------------------------------------------------------------
class ObservationBase(BaseModel):
    observation_id: str
    timestamp: datetime
    country: str
    state: str
    city: str
    station_name: str
    station_id: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    pollutant: str
    pollutant_value: Optional[float] = None
    unit: Optional[str] = None
    reported_aqi: Optional[float] = None
    calculated_aqi: Optional[float] = None
    aqi_category: Optional[str] = None
    data_quality_status: Optional[str] = None
    data_source: Optional[str] = None
    retrieval_timestamp: Optional[datetime] = None


class ObservationOut(ObservationBase):
    model_config = ConfigDict(from_attributes=True)


class ObservationPage(BaseModel):
    total: int
    offset: int
    limit: int
    records: List[ObservationOut]


# ---------------------------------------------------------------------------
# Station
# ---------------------------------------------------------------------------
class StationOut(BaseModel):
    station_id: str
    station_name: str
    state: str
    city: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    n_pollutants_reported: int = 0
    last_update: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Coverage / summary
# ---------------------------------------------------------------------------
class CoverageOut(BaseModel):
    n_states: int
    n_cities: int
    n_stations: int
    n_records: int
    pollutants: List[str]
    states: List[str]
    latest_timestamp: Optional[str] = None
    data_age_minutes: Optional[float] = None
    stale: bool = False


class PollutantStatOut(BaseModel):
    pollutant: str
    unit: str
    n_records: int
    n_valid: int
    mean: Optional[float] = None
    median: Optional[float] = None
    min: Optional[float] = None
    max: Optional[float] = None
    std: Optional[float] = None


class StateSummaryOut(BaseModel):
    state: str
    n_stations: int
    n_cities: int
    n_records: int
    pm25_avg: Optional[float] = None
    pm10_avg: Optional[float] = None
    no2_avg: Optional[float] = None
    so2_avg: Optional[float] = None
    co_avg: Optional[float] = None
    o3_avg: Optional[float] = None
    nh3_avg: Optional[float] = None


class StateOverviewOut(BaseModel):
    state: str
    n_stations: int
    n_cities: int
    n_records: int
    pm25_avg: Optional[float] = None
    pm10_avg: Optional[float] = None


class StateDetailOut(BaseModel):
    state: str
    n_stations: int
    n_cities: int
    n_records: int
    pollutants: List["PollutantStatOut"] = []


class StationBriefOut(BaseModel):
    station_name: str
    station_id: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class CityDetailOut(BaseModel):
    state: str
    city: str
    n_stations: int
    n_records: int
    stations: List[StationBriefOut] = []
    pollutants: List["PollutantStatOut"] = []


class CitySummaryOut(BaseModel):
    state: str
    city: str
    n_stations: int
    n_records: int
    pm25_avg: Optional[float] = None
    pm10_avg: Optional[float] = None
    no2_avg: Optional[float] = None
    so2_avg: Optional[float] = None
    co_avg: Optional[float] = None
    o3_avg: Optional[float] = None
    nh3_avg: Optional[float] = None


# ---------------------------------------------------------------------------
# AQI
# ---------------------------------------------------------------------------
class AQICategoryOut(BaseModel):
    aqi_range: str
    category: str


class SubIndexOut(BaseModel):
    pollutant: str
    value: float
    concentration: Optional[float] = None
    category: Optional[str] = None


class StationAQIOut(BaseModel):
    station: str
    station_id: Optional[str] = None
    state: str
    city: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    n_pollutants: int = 0
    subindices: List[SubIndexOut] = []
    overall_aqi: Optional[float] = None
    overall_aqi_category: Optional[str] = None
    aqi_data_sufficient: bool = False


# ---------------------------------------------------------------------------
# Error
# ---------------------------------------------------------------------------
class ErrorOut(BaseModel):
    error: str
    detail: Optional[str] = None
    status_code: int
