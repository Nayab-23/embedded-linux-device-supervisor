from __future__ import annotations

from pathlib import Path
import sys

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.core.config import HeartbeatSettings, RecoverySettings, Settings, Thresholds


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        host="127.0.0.1",
        port=8000,
        db_path=str(tmp_path / "supervisor.db"),
        poll_interval_seconds=30,
        thresholds=Thresholds(
            cpu_percent_warning=75,
            cpu_percent_critical=90,
            memory_percent_warning=75,
            memory_percent_critical=90,
            disk_percent_warning=80,
            disk_percent_critical=92,
            cpu_temp_warning_c=70,
            cpu_temp_critical_c=82,
            storage_free_warning_gb=2,
            storage_free_critical_gb=1,
        ),
        recovery=RecoverySettings(),
        heartbeat=HeartbeatSettings(enabled=False, pin=None),
    )
