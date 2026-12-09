"""
models/live_aqi.py
==================
Database models for the live/near-real-time air-quality module.

The existing ``monitoring_stations`` and ``air_quality_observations`` tables
remain the canonical station registry and time-series store. The tables here
add a fast, denormalised "latest snapshot" cache per station plus ingestion
state used by the freshness/status endpoints.

Using separate tables means the module can be deployed without an ALTER TABLE
migration on the existing analytical tables.
"""

from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)

from app.database.session import Base


def _utcnow() -> datetime:
    """Naive UTC timestamp (DB columns are timezone-naive)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class LiveStationSnapshot(Base):
    """The latest validated reading set for one monitoring station."""

    __tablename__ = "live_station_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    station_id = Column(String(255), unique=True, nullable=False, index=True)
    station_name = Column(String(255), nullable=False)
    state = Column(String(120), nullable=True, index=True)
    city = Column(String(120), nullable=True, index=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    agency = Column(String(120), nullable=True)
    source_station_name = Column(String(255), nullable=True)

    observation_time = Column(DateTime, nullable=True, index=True)
    retrieval_time = Column(DateTime, nullable=True)

    source_name = Column(String(200), nullable=True)
    source_url = Column(Text, nullable=True)
    source_license = Column(String(200), nullable=True)

    aqi_status = Column(String(40), nullable=False, default="no_data")
    official_aqi = Column(Float, nullable=True)
    official_aqi_category = Column(String(40), nullable=True)
    calculated_aqi = Column(Float, nullable=True)
    calculated_aqi_category = Column(String(40), nullable=True)
    indicative_max_sub_index = Column(Float, nullable=True)
    indicative_category = Column(String(40), nullable=True)
    dominant_pollutant = Column(String(20), nullable=True)

    n_pollutants = Column(Integer, default=0)
    n_valid_pollutants = Column(Integer, default=0)
    data_quality_status = Column(String(30), nullable=True)

    # JSON text columns keep the schema portable between SQLite and
    # PostgreSQL without requiring JSON/JSONB-specific migrations.
    pollutants_json = Column(Text, nullable=True)
    sub_indices_json = Column(Text, nullable=True)
    sufficiency_json = Column(Text, nullable=True)
    methodology_json = Column(Text, nullable=True)
    quality_json = Column(Text, nullable=True)

    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    __table_args__ = (
        Index("ix_live_snapshot_state_city", "state", "city"),
        Index("ix_live_snapshot_observation", "observation_time"),
        UniqueConstraint("station_id", name="uq_live_station_snapshot"),
    )


class LiveIngestionState(Base):
    """Single-row state for the scheduled provider ingestion."""

    __tablename__ = "live_ingestion_state"

    id = Column(Integer, primary_key=True, default=1)
    status = Column(String(40), nullable=False, default="idle")
    last_trigger = Column(String(40), nullable=True)
    last_attempt_at = Column(DateTime, nullable=True)
    last_success_at = Column(DateTime, nullable=True)
    last_error_at = Column(DateTime, nullable=True)
    last_error = Column(Text, nullable=True)

    last_records = Column(Integer, default=0)
    last_inserted = Column(Integer, default=0)
    last_duplicates = Column(Integer, default=0)
    last_stations = Column(Integer, default=0)
    last_duration_ms = Column(Integer, default=0)

    last_snapshot_time = Column(DateTime, nullable=True)
    provider_updated_at = Column(DateTime, nullable=True)
    next_scheduled_at = Column(DateTime, nullable=True)

    source_name = Column(String(200), nullable=True)
    source_url = Column(Text, nullable=True)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)
