"""
app/main.py
===========
FastAPI application entry point for the India Air Quality Analytics backend.
"""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import (
    PROJECT_NAME, API_V1_STR, BACKEND_CORS_ORIGINS,
)
from app.api.v1.endpoints import router as api_router
from app.api.v1.live_aqi import router as live_router
from app.database.session import init_db
from app.services.air_quality_ingestion import (
    bootstrap_live_data,
    start_scheduler,
    stop_scheduler,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    # Build the live snapshot cache from already-stored official observations
    # so the Live AQI page works even before the first provider retrieval.
    await asyncio.to_thread(bootstrap_live_data)
    # The scheduler is a no-op when LIVE_INGESTION_ENABLED is false or the
    # data.gov.in API key is missing.
    await start_scheduler()
    try:
        yield
    finally:
        await stop_scheduler()


app = FastAPI(
    title=PROJECT_NAME,
    description="Nationwide air-quality analytics platform (CPCB / data.gov.in)",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# CORS - configure origins via env var (comma-separated)
origins = [o.strip() for o in BACKEND_CORS_ORIGINS.split(",") if o.strip()]
# Starlette forbids credentials together with a wildcard origin.
allow_credentials = bool(origins) and "*" not in origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins if origins else ["*"],
    allow_credentials=allow_credentials,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=API_V1_STR)
app.include_router(live_router, prefix=API_V1_STR)


@app.get("/", tags=["System"])
def root():
    return {
        "service": PROJECT_NAME,
        "docs": "/docs",
        "health": f"{API_V1_STR}/health",
    }
