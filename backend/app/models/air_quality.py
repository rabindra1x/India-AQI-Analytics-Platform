"""
models/air_quality.py
=====================
SQLAlchemy ORM models for the India Air Quality Analytics platform.

Schema supports the standardized observation model:
  observation_id, timestamp, country, state, city, station_name, station_id,
  latitude, longitude, pollutant, pollutant_value, unit, reported_aqi,
  data_source, retrieval_timestamp, data_quality_status

Designed for SQLite (local dev) but portable to PostgreSQL+PostGIS by changing
DATABASE_URL. Add PostGIS Geography columns when PostGIS is available.
"""

from datetime import datetime, timezone
from sqlalchemy import (
    Column, Integer, String, Float, DateTime, Boolean,
    Text, ForeignKey, Index, UniqueConstraint,
)
from sqlalchemy.orm import relationship
from app.database.session import Base


def _utcnow() -> datetime:
    """Naive UTC timestamp (the DB columns are timezone-naive)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class DataSource(Base):
    __tablename__ = "data_sources"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    url = Column(Text, nullable=True)
    license = Column(String(200), nullable=True)
    frequency = Column(String(100), nullable=True)
    coverage = Column(String(200), nullable=True)
    created_at = Column(DateTime, default=_utcnow)

    # NOTE: Observations reference a source by the free-text ``data_source``
    # column, not by a foreign key. Do not add a relationship here without a
    # real FK column, otherwise SQLAlchemy cannot configure the mappers and
    # every query on AirQualityObservation fails.


class MonitoringStation(Base):
    __tablename__ = "monitoring_stations"

    station_id = Column(String(100), primary_key=True, index=True)
    station_name = Column(String(255), nullable=False)
    state = Column(String(100), nullable=False, index=True)
    city = Column(String(100), nullable=False, index=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    agency = Column(String(100), nullable=True)
    n_pollutants_reported = Column(Integer, default=0)
    last_update = Column(String(50), nullable=True)
    created_at = Column(DateTime, default=_utcnow)

    observations = relationship("AirQualityObservation", back_populates="station")

    __table_args__ = (
        Index("ix_stations_state_city", "state", "city"),
    )


class AirQualityObservation(Base):
    __tablename__ = "air_quality_observations"

    id = Column(Integer, primary_key=True, index=True)
    observation_id = Column(String(64), unique=True, nullable=False, index=True)
    timestamp = Column(DateTime, nullable=False, index=True)
    country = Column(String(50), default="India")
    state = Column(String(100), nullable=False, index=True)
    city = Column(String(100), nullable=False, index=True)
    station_name = Column(String(255), nullable=False)
    station_id = Column(String(100), ForeignKey("monitoring_stations.station_id"),
                        nullable=True, index=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    pollutant = Column(String(20), nullable=False, index=True)
    pollutant_value = Column(Float, nullable=True)
    unit = Column(String(20), nullable=True)
    reported_aqi = Column(Float, nullable=True)
    calculated_aqi = Column(Float, nullable=True)
    aqi_category = Column(String(30), nullable=True)
    data_quality_status = Column(String(20), nullable=True)
    # False when the reading must not drive the AQI (missing, negative,
    # misplaced or physically implausible). Duplicates stay usable.
    aqi_usable = Column(Boolean, nullable=True, default=True)
    data_source = Column(String(100), nullable=True)
    retrieval_timestamp = Column(DateTime, nullable=True)
    subindices_json = Column(Text, nullable=True)

    station = relationship("MonitoringStation", back_populates="observations")

    __table_args__ = (
        Index("ix_obs_state_timestamp", "state", "timestamp"),
        Index("ix_obs_city_timestamp", "city", "timestamp"),
        Index("ix_obs_pollutant", "pollutant"),
        UniqueConstraint("observation_id", name="uq_observation_id"),
    )


class DataQualityFlag(Base):
    __tablename__ = "data_quality_flags"

    id = Column(Integer, primary_key=True, index=True)
    observation_id = Column(String(64), nullable=False, index=True)
    check_name = Column(String(100), nullable=False)
    flag_value = Column(Boolean, default=False)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=_utcnow)


class IngestionLog(Base):
    __tablename__ = "ingestion_logs"

    id = Column(Integer, primary_key=True, index=True)
    source_name = Column(String(200), nullable=False)
    source_url = Column(Text, nullable=True)
    record_count = Column(Integer, default=0)
    retrieval_timestamp = Column(DateTime, nullable=True)
    status = Column(String(50), nullable=True)
    message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=_utcnow)
