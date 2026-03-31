from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Any

from backend.core.config import Settings
from backend.db import DatabaseStore
from backend.services.alerts import AlertEngine, AlertSignal
from backend.services.devices import DeviceDetector
from backend.services.gpio_heartbeat import GPIOHeartbeat
from backend.services.recovery import RecoveryManager
from backend.services.telemetry import TelemetryCollector


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class SupervisorRuntime:
    def __init__(self, settings: Settings, *, start_background_tasks: bool = True) -> None:
        self.settings = settings
        self.logger = logging.getLogger("embedded_linux_device_supervisor.runtime")
        self.store = DatabaseStore(settings.db_path)
        self.telemetry = TelemetryCollector()
        self.device_detector = DeviceDetector()
        self.alert_engine = AlertEngine()
        self.heartbeat = GPIOHeartbeat(settings.heartbeat)
        self.recovery = RecoveryManager(project_root=str(Path(settings.db_path).resolve().parent.parent))
        self.start_background_tasks = start_background_tasks
        self.service_started_at = _iso_now()
        self.last_collection_at: str | None = None
        self.last_self_check: dict[str, Any] | None = None
        self.last_snapshot: dict[str, Any] | None = None
        self._task: asyncio.Task[None] | None = None
        self._collect_lock = Lock()

    async def start(self) -> None:
        self.store.initialize()
        self.store.ensure_default_config(self.default_config, updated_at=_iso_now())
        self._run_startup_self_check()
        await asyncio.to_thread(self.collect_once)
        if self.start_background_tasks:
            self._task = asyncio.create_task(self._poll_loop())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        self.heartbeat.cleanup()

    @property
    def default_config(self) -> dict[str, Any]:
        return self.settings.to_runtime_dict()

    def get_config(self) -> dict[str, Any]:
        return self.store.get_config(self.default_config)

    def update_config(self, patch: dict[str, Any]) -> dict[str, Any]:
        updated = self.store.update_config(patch, self.default_config, _iso_now())
        self.store.write_event(
            created_at=_iso_now(),
            level="info",
            event_type="config_updated",
            message="Runtime configuration updated",
            metadata={"patch": patch},
        )
        return updated

    def get_metrics(self) -> dict[str, Any]:
        snapshot = self._require_snapshot()
        return snapshot["metrics"]

    def get_devices(self) -> dict[str, Any]:
        snapshot = self._require_snapshot()
        return snapshot["devices"]

    def get_health(self) -> dict[str, Any]:
        snapshot = self._require_snapshot()
        active_alerts = list(self.store.get_active_alerts().values())
        return {
            "status": snapshot["health_status"],
            "last_collection_at": self.last_collection_at,
            "active_alert_count": len(active_alerts),
            "active_alerts": active_alerts,
            "service_started_at": self.service_started_at,
            "self_check": self.last_self_check,
        }

    def get_service_status(self) -> dict[str, Any]:
        snapshot = self._require_snapshot()
        return {
            "service_name": "embedded-linux-device-supervisor",
            "service_started_at": self.service_started_at,
            "last_collection_at": self.last_collection_at,
            "poll_interval_seconds": self.get_config()["poll_interval_seconds"],
            "health_status": snapshot["health_status"],
            "database_path": self.settings.db_path,
            "gpio_heartbeat": snapshot["devices"]["gpio_heartbeat"],
            "self_check": self.last_self_check,
        }

    def get_summary(self) -> dict[str, Any]:
        snapshot = self._require_snapshot()
        active_alerts = list(self.store.get_active_alerts().values())
        return {
            "captured_at": snapshot["captured_at"],
            "metrics": snapshot["metrics"],
            "devices": snapshot["devices"],
            "health": self.get_health(),
            "service": self.get_service_status(),
            "alerts": {
                "active": active_alerts,
                "recent": self.store.list_recent_alerts(limit=10),
                "recent_events": self.store.list_recent_events(limit=10),
            },
            "summary": snapshot["summary"],
        }

    def collect_once(self) -> dict[str, Any]:
        with self._collect_lock:
            config = self.get_config()
            metrics = self.telemetry.collect()
            self.heartbeat.tick()
            devices = self.device_detector.collect(self.heartbeat.snapshot())
            signals = self.alert_engine.evaluate(metrics, devices, config)
            health_status = self.alert_engine.overall_status(signals)

            self._reconcile_alerts(signals, config)

            summary = {
                "status": health_status,
                "alert_counts": {
                    "critical": sum(1 for signal in signals if signal.severity == "critical"),
                    "warning": sum(1 for signal in signals if signal.severity == "warning"),
                },
                "device_summary": {
                    "camera_present": devices["camera"]["present"],
                    "serial_device_count": devices["serial"]["count"],
                    "usb_device_count": devices["usb"]["count"],
                },
            }

            self.store.save_snapshot(metrics["captured_at"], metrics, devices, health_status, summary)
            self.last_collection_at = metrics["captured_at"]
            self.last_snapshot = {
                "captured_at": metrics["captured_at"],
                "metrics": metrics,
                "devices": devices,
                "health_status": health_status,
                "summary": summary,
            }
            self.logger.info("Collected telemetry snapshot", extra={"event": "snapshot_collected"})
            return self.last_snapshot

    async def _poll_loop(self) -> None:
        while True:
            await asyncio.sleep(self.settings.poll_interval_seconds)
            try:
                await asyncio.to_thread(self.collect_once)
            except Exception as exc:
                self.logger.exception("Background collection failed: %s", exc)

    def _run_startup_self_check(self) -> None:
        checks = {
            "database_writable": Path(self.settings.db_path).expanduser().parent.exists(),
            "poll_interval_seconds": self.settings.poll_interval_seconds,
            "heartbeat_enabled": self.settings.heartbeat.enabled,
        }
        self.last_self_check = {
            "checked_at": _iso_now(),
            "status": "ok",
            "checks": checks,
        }
        self.store.write_event(
            created_at=_iso_now(),
            level="info",
            event_type="startup_self_check",
            message="Startup self-check passed",
            metadata=checks,
        )

    def _reconcile_alerts(self, signals: list[AlertSignal], config: dict[str, Any]) -> None:
        active_alerts = self.store.get_active_alerts()
        active_keys = set(active_alerts)
        current_keys = set()

        for signal in signals:
            current_keys.add(signal.alert_key)
            previous = active_alerts.get(signal.alert_key)
            if previous and previous["severity"] == signal.severity and previous["message"] == signal.message:
                continue

            signal_payload = signal.to_dict()
            if signal.severity == "critical" and config["recovery"]["auto_execute"]:
                signal_payload["metadata"]["recovery"] = self.recovery.execute(signal, config)

            self.store.set_active_alert(signal_payload, created_at=_iso_now())
            self.store.write_event(
                created_at=_iso_now(),
                level=signal.severity,
                event_type="alert_transition",
                message=signal.message,
                metadata=signal_payload,
            )

        for alert_key in sorted(active_keys - current_keys):
            previous = active_alerts[alert_key]
            message = f"{alert_key} recovered"
            self.store.resolve_alert(
                alert_key=alert_key,
                created_at=_iso_now(),
                message=message,
                metadata={"previous": previous},
            )
            self.store.write_event(
                created_at=_iso_now(),
                level="info",
                event_type="alert_resolved",
                message=message,
                metadata={"previous": previous},
            )

    def _require_snapshot(self) -> dict[str, Any]:
        if self.last_snapshot is not None:
            return self.last_snapshot
        snapshot = self.store.get_latest_snapshot()
        if snapshot is None:
            raise RuntimeError("No snapshot available yet")
        self.last_snapshot = snapshot
        return snapshot
