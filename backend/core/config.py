from __future__ import annotations

import os
from dataclasses import dataclass, field


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    return float(raw) if raw is not None else default


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    return int(raw) if raw is not None else default


@dataclass(slots=True)
class Thresholds:
    cpu_percent_warning: float = 75.0
    cpu_percent_critical: float = 90.0
    memory_percent_warning: float = 75.0
    memory_percent_critical: float = 90.0
    disk_percent_warning: float = 80.0
    disk_percent_critical: float = 92.0
    cpu_temp_warning_c: float = 70.0
    cpu_temp_critical_c: float = 82.0
    storage_free_warning_gb: float = 2.0
    storage_free_critical_gb: float = 1.0

    @classmethod
    def from_env(cls) -> "Thresholds":
        return cls(
            cpu_percent_warning=_env_float("ELS_CPU_WARN", 75.0),
            cpu_percent_critical=_env_float("ELS_CPU_CRIT", 90.0),
            memory_percent_warning=_env_float("ELS_MEM_WARN", 75.0),
            memory_percent_critical=_env_float("ELS_MEM_CRIT", 90.0),
            disk_percent_warning=_env_float("ELS_DISK_WARN", 80.0),
            disk_percent_critical=_env_float("ELS_DISK_CRIT", 92.0),
            cpu_temp_warning_c=_env_float("ELS_CPU_TEMP_WARN", 70.0),
            cpu_temp_critical_c=_env_float("ELS_CPU_TEMP_CRIT", 82.0),
            storage_free_warning_gb=_env_float("ELS_STORAGE_FREE_WARN_GB", 2.0),
            storage_free_critical_gb=_env_float("ELS_STORAGE_FREE_CRIT_GB", 1.0),
        )

    def to_dict(self) -> dict[str, float]:
        return {
            "cpu_percent_warning": self.cpu_percent_warning,
            "cpu_percent_critical": self.cpu_percent_critical,
            "memory_percent_warning": self.memory_percent_warning,
            "memory_percent_critical": self.memory_percent_critical,
            "disk_percent_warning": self.disk_percent_warning,
            "disk_percent_critical": self.disk_percent_critical,
            "cpu_temp_warning_c": self.cpu_temp_warning_c,
            "cpu_temp_critical_c": self.cpu_temp_critical_c,
            "storage_free_warning_gb": self.storage_free_warning_gb,
            "storage_free_critical_gb": self.storage_free_critical_gb,
        }


@dataclass(slots=True)
class RecoverySettings:
    auto_execute: bool = False
    disk_cleanup_paths: list[str] = field(default_factory=lambda: ["./tmp"])
    disk_cleanup_max_age_days: int = 7
    allow_network_restart: bool = False

    @classmethod
    def from_env(cls) -> "RecoverySettings":
        paths = os.getenv("ELS_RECOVERY_DISK_PATHS", "./tmp")
        return cls(
            auto_execute=_env_bool("ELS_RECOVERY_AUTO_EXECUTE", False),
            disk_cleanup_paths=[item.strip() for item in paths.split(",") if item.strip()],
            disk_cleanup_max_age_days=_env_int("ELS_RECOVERY_DISK_MAX_AGE_DAYS", 7),
            allow_network_restart=_env_bool("ELS_RECOVERY_ALLOW_NETWORK_RESTART", False),
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "auto_execute": self.auto_execute,
            "disk_cleanup_paths": self.disk_cleanup_paths,
            "disk_cleanup_max_age_days": self.disk_cleanup_max_age_days,
            "allow_network_restart": self.allow_network_restart,
        }


@dataclass(slots=True)
class HeartbeatSettings:
    enabled: bool = False
    pin: int | None = None

    @classmethod
    def from_env(cls) -> "HeartbeatSettings":
        raw_pin = os.getenv("ELS_GPIO_HEARTBEAT_PIN")
        pin = int(raw_pin) if raw_pin else None
        return cls(
            enabled=_env_bool("ELS_GPIO_HEARTBEAT_ENABLED", False),
            pin=pin,
        )

    def to_dict(self) -> dict[str, object]:
        return {"enabled": self.enabled, "pin": self.pin}


@dataclass(slots=True)
class Settings:
    host: str = "0.0.0.0"
    port: int = 8000
    db_path: str = "./data/supervisor.db"
    poll_interval_seconds: int = 10
    thresholds: Thresholds = field(default_factory=Thresholds)
    recovery: RecoverySettings = field(default_factory=RecoverySettings)
    heartbeat: HeartbeatSettings = field(default_factory=HeartbeatSettings)

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            host=os.getenv("ELS_HOST", "0.0.0.0"),
            port=_env_int("ELS_PORT", 8000),
            db_path=os.getenv("ELS_DB_PATH", "./data/supervisor.db"),
            poll_interval_seconds=_env_int("ELS_POLL_INTERVAL", 10),
            thresholds=Thresholds.from_env(),
            recovery=RecoverySettings.from_env(),
            heartbeat=HeartbeatSettings.from_env(),
        )

    def to_runtime_dict(self) -> dict[str, object]:
        return {
            "host": self.host,
            "port": self.port,
            "db_path": self.db_path,
            "poll_interval_seconds": self.poll_interval_seconds,
            "thresholds": self.thresholds.to_dict(),
            "recovery": self.recovery.to_dict(),
            "heartbeat": self.heartbeat.to_dict(),
        }
