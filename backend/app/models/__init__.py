"""SQLAlchemy models.

Importing this package registers every model on ``Base.metadata`` so that
``init_db()`` can create all tables, including the live AQI tables.
"""

from app.models.air_quality import (  # noqa: F401
    AirQualityObservation,
    DataQualityFlag,
    DataSource,
    IngestionLog,
    MonitoringStation,
)
from app.models.live_aqi import LiveIngestionState, LiveStationSnapshot  # noqa: F401

__all__ = [
    "AirQualityObservation",
    "DataQualityFlag",
    "DataSource",
    "IngestionLog",
    "MonitoringStation",
    "LiveIngestionState",
    "LiveStationSnapshot",
]
