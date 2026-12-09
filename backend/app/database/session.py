"""
database/session.py
===================
SQLAlchemy session factory.

Uses DATABASE_URL from config. Defaults to a local SQLite file so the backend
runs without PostgreSQL. To use PostgreSQL+PostGIS in production, set
DATABASE_URL in .env, e.g.
  postgresql+psycopg2://user:password@localhost:5432/airquality
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

from app.core.config import DATABASE_URL

connect_args = {}
if DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(DATABASE_URL, connect_args=connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """FastAPI dependency that yields a SQLAlchemy session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Create all tables."""
    # Import the model package inside the function to avoid a circular import
    # (models import Base from this module) while ensuring every table is
    # registered before create_all runs.
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
