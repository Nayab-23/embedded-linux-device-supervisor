from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from backend.services.runtime import SupervisorRuntime

router = APIRouter(prefix="/api", tags=["api"])


class ThresholdPatch(BaseModel):
    cpu_percent_warning: float | None = None
    cpu_percent_critical: float | None = None
    memory_percent_warning: float | None = None
    memory_percent_critical: float | None = None
    disk_percent_warning: float | None = None
    disk_percent_critical: float | None = None
    cpu_temp_warning_c: float | None = None
    cpu_temp_critical_c: float | None = None
    storage_free_warning_gb: float | None = None
    storage_free_critical_gb: float | None = None


class RecoveryPatch(BaseModel):
    auto_execute: bool | None = None
    disk_cleanup_paths: list[str] | None = None
    disk_cleanup_max_age_days: int | None = None
    allow_network_restart: bool | None = None


class HeartbeatPatch(BaseModel):
    enabled: bool | None = None
    pin: int | None = None


class ConfigPatch(BaseModel):
    poll_interval_seconds: int | None = Field(default=None, ge=2, le=3600)
    thresholds: ThresholdPatch | None = None
    recovery: RecoveryPatch | None = None
    heartbeat: HeartbeatPatch | None = None


def _runtime(request: Request) -> SupervisorRuntime:
    runtime = getattr(request.app.state, "runtime", None)
    if runtime is None:
        raise HTTPException(status_code=503, detail="Runtime is not initialized")
    return runtime


@router.get("/summary")
async def summary(request: Request) -> dict[str, Any]:
    return _runtime(request).get_summary()


@router.get("/metrics")
async def metrics(request: Request) -> dict[str, Any]:
    return _runtime(request).get_metrics()


@router.get("/health")
async def health(request: Request) -> dict[str, Any]:
    return _runtime(request).get_health()


@router.get("/devices")
async def devices(request: Request) -> dict[str, Any]:
    return _runtime(request).get_devices()


@router.get("/alerts")
async def alerts(request: Request, limit: int = Query(default=25, ge=1, le=200)) -> dict[str, Any]:
    runtime = _runtime(request)
    return {
        "active": list(runtime.store.get_active_alerts().values()),
        "recent": runtime.store.list_recent_alerts(limit=limit),
    }


@router.get("/events")
async def events(request: Request, limit: int = Query(default=25, ge=1, le=200)) -> dict[str, Any]:
    return {"events": _runtime(request).store.list_recent_events(limit=limit)}


@router.get("/config")
async def config(request: Request) -> dict[str, Any]:
    return _runtime(request).get_config()


@router.put("/config")
async def update_config(request: Request, payload: ConfigPatch) -> dict[str, Any]:
    patch = payload.model_dump(exclude_none=True)
    return _runtime(request).update_config(patch)


@router.get("/service")
async def service(request: Request) -> dict[str, Any]:
    return _runtime(request).get_service_status()
