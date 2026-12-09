"""
services/air_quality_ingestion.py
=================================
Scheduling and lifecycle glue for the live AQI ingestion pipeline.

The actual retrieval/normalisation/persistence logic lives in
``services/live_aqi_service.py``. This module is responsible for:

* bootstrapping the live snapshot cache from already-stored observations so
  the module is useful immediately after deployment,
* running the documented data.gov.in retrieval periodically with a
  configurable interval,
* never crashing the API when the provider is unavailable or the API key is
  missing,
* exposing scheduler diagnostics through ``/api/v1/live/status``.

The scheduler is an in-process asyncio task. It is intentionally simple: a
single backend instance runs the ingestion. If the deployment scales to
multiple workers, move this to a dedicated worker/cron process (see README).
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from app.core.config import (
    DATA_GOV_IN_API_KEY,
    LIVE_API_RETRY_ATTEMPTS,
    LIVE_INGESTION_ENABLED,
    LIVE_INGESTION_INTERVAL_MINUTES,
    LIVE_REQUEST_COOLDOWN_SECONDS,
)
from app.database.session import SessionLocal, init_db
from app.services.live_aqi_service import (
    LiveSourceError,
    bootstrap_snapshots_from_observations,
    clear_cache,
    get_or_create_ingestion_state,
    ingest_provider_snapshot,
)

logger = logging.getLogger(__name__)

_UTC = timezone.utc


def _utcnow() -> datetime:
    return datetime.now(_UTC).replace(tzinfo=None)


# ---------------------------------------------------------------------------
# Runtime state
# ---------------------------------------------------------------------------

_TASK: Optional[asyncio.Task] = None
_STOP_EVENT: Optional[asyncio.Event] = None
_LOCK = asyncio.Lock()

_STATE: Dict[str, Any] = {
    "enabled": LIVE_INGESTION_ENABLED,
    "provider_configured": bool(DATA_GOV_IN_API_KEY),
    "started": False,
    "running": False,
    "last_cycle_started": None,
    "last_cycle_finished": None,
    "last_cycle_status": None,
    "last_cycle_trigger": None,
    "last_cycle_error": None,
    "last_cycle_summary": None,
    "next_run_at": None,
    "cycles_completed": 0,
    "bootstrap_completed": False,
    "bootstrap_stations": 0,
}


def scheduler_info() -> Dict[str, Any]:
    """Serialisable scheduler diagnostics for the status endpoint."""
    return {
        **_STATE,
        "interval_minutes": LIVE_INGESTION_INTERVAL_MINUTES,
        "retry_attempts": LIVE_API_RETRY_ATTEMPTS,
        "request_cooldown_seconds": LIVE_REQUEST_COOLDOWN_SECONDS,
        "mode": "in-process asyncio task",
        "note": (
            "The scheduler controls how often the backend re-reads the provider. "
            "It does not change the provider's own observation frequency. Always "
            "read the station observation timestamp."
        ),
    }


# ---------------------------------------------------------------------------
# Synchronous cycle (runs in a worker thread)
# ---------------------------------------------------------------------------


def run_ingestion_cycle(trigger: str = "scheduled") -> Dict[str, Any]:
    """Run one ingestion cycle in its own DB session.

    Never raises: provider/configuration failures are recorded and returned so
    the API stays up and the status endpoint can explain what happened.
    """
    _STATE["last_cycle_started"] = _utcnow().isoformat()
    _STATE["last_cycle_trigger"] = trigger
    _STATE["running"] = True

    db = SessionLocal()
    try:
        summary = ingest_provider_snapshot(db, trigger=trigger)
    except LiveSourceError as exc:
        summary = {"status": "error", "trigger": trigger, "error": str(exc)}
        logger.warning("Live ingestion cycle failed: %s", exc)
    except Exception as exc:  # noqa: BLE001 - background task must not die
        summary = {
            "status": "error",
            "trigger": trigger,
            "error": f"{type(exc).__name__}: {exc}",
        }
        logger.exception("Unexpected error in live ingestion cycle")
    finally:
        db.close()

    _STATE["running"] = False
    _STATE["last_cycle_finished"] = _utcnow().isoformat()
    _STATE["last_cycle_status"] = summary.get("status")
    _STATE["last_cycle_error"] = summary.get("error")
    _STATE["last_cycle_summary"] = summary
    if summary.get("status") == "success":
        _STATE["cycles_completed"] += 1
        clear_cache()
    return summary


def bootstrap_live_data() -> Dict[str, Any]:
    """Create live snapshots from stored observations if the cache is empty."""
    init_db()
    db = SessionLocal()
    try:
        created = bootstrap_snapshots_from_observations(db)
        _STATE["bootstrap_completed"] = True
        _STATE["bootstrap_stations"] = created
        return {"stations": created}
    except Exception as exc:  # noqa: BLE001 - startup must not fail hard
        logger.exception("Live snapshot bootstrap failed")
        return {"stations": 0, "error": f"{type(exc).__name__}: {exc}"}
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Async scheduler
# ---------------------------------------------------------------------------


async def _initial_cycle_is_needed() -> bool:
    """Return True when there is no recent successful ingestion."""
    db = SessionLocal()
    try:
        state = get_or_create_ingestion_state(db)
        if state.last_success_at is None:
            return True
        age = _utcnow() - state.last_success_at
        cooldown = timedelta(minutes=max(1, LIVE_INGESTION_INTERVAL_MINUTES))
        return age >= cooldown
    except Exception:  # noqa: BLE001 - status is best effort
        return True
    finally:
        db.close()


async def _run_loop(stop_event: asyncio.Event) -> None:
    interval = max(5, LIVE_INGESTION_INTERVAL_MINUTES) * 60
    try:
        if await _initial_cycle_is_needed():
            _STATE["last_cycle_status"] = "starting"
            await asyncio.to_thread(run_ingestion_cycle, "startup")
        else:
            _STATE["last_cycle_status"] = "warm"

        while not stop_event.is_set():
            _STATE["next_run_at"] = (
                _utcnow() + timedelta(seconds=interval)
            ).isoformat()
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=interval)
                # Stop event was set.
                break
            except asyncio.TimeoutError:
                pass
            if stop_event.is_set():
                break
            await asyncio.to_thread(run_ingestion_cycle, "scheduled")
    except asyncio.CancelledError:  # pragma: no cover - shutdown path
        logger.info("Live ingestion scheduler cancelled")
        raise
    except Exception:  # noqa: BLE001 - keep the API alive
        logger.exception("Live ingestion scheduler stopped unexpectedly")
        _STATE["last_cycle_status"] = "scheduler_error"
    finally:
        _STATE["running"] = False
        _STATE["next_run_at"] = None


async def start_scheduler() -> Dict[str, Any]:
    """Start the background scheduler if it is enabled and configured."""
    global _TASK, _STOP_EVENT

    async with _LOCK:
        _STATE["enabled"] = LIVE_INGESTION_ENABLED
        _STATE["provider_configured"] = bool(DATA_GOV_IN_API_KEY)

        if not LIVE_INGESTION_ENABLED:
            _STATE["started"] = False
            _STATE["last_cycle_status"] = "disabled"
            return scheduler_info()

        if not DATA_GOV_IN_API_KEY:
            _STATE["started"] = False
            _STATE["last_cycle_status"] = "not_configured"
            _STATE["last_cycle_error"] = (
                "DATA_GOV_IN_API_KEY is not configured on the backend; scheduled "
                "retrieval is unavailable. Stored observations are still served "
                "with their real timestamps."
            )
            logger.warning("Live ingestion disabled: DATA_GOV_IN_API_KEY is not set")
            return scheduler_info()

        if _TASK is not None and not _TASK.done():
            return scheduler_info()

        _STOP_EVENT = asyncio.Event()
        _TASK = asyncio.create_task(_run_loop(_STOP_EVENT), name="live-aqi-ingestion")
        _STATE["started"] = True
        _STATE["running"] = True
        logger.info(
            "Live ingestion scheduler started (interval %s minutes)",
            LIVE_INGESTION_INTERVAL_MINUTES,
        )
        return scheduler_info()


async def stop_scheduler() -> None:
    """Stop the background scheduler during application shutdown."""
    global _TASK, _STOP_EVENT

    async with _LOCK:
        if _STOP_EVENT is not None:
            _STOP_EVENT.set()
        if _TASK is not None:
            _TASK.cancel()
            try:
                await _TASK
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass
        _TASK = None
        _STOP_EVENT = None
        _STATE["started"] = False
        _STATE["running"] = False
        _STATE["next_run_at"] = None


def scheduler_is_running() -> bool:
    return bool(_TASK is not None and not _TASK.done())


def cooldown_remaining_seconds() -> int:
    """Seconds until another manual trigger is allowed."""
    finished = _STATE.get("last_cycle_finished")
    if not finished:
        return 0
    try:
        last = datetime.fromisoformat(str(finished))
    except ValueError:
        return 0
    elapsed = (_utcnow() - last).total_seconds()
    return max(0, int(LIVE_REQUEST_COOLDOWN_SECONDS - elapsed))
