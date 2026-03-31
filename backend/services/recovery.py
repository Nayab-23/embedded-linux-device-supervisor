from __future__ import annotations

import os
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from backend.services.alerts import AlertSignal


class RecoveryManager:
    """Safe, opt-in hooks for common failure classes."""

    def __init__(self, project_root: str) -> None:
        self.project_root = Path(project_root).resolve()

    def execute(self, signal: AlertSignal, config: dict[str, Any]) -> dict[str, Any]:
        recovery = config.get("recovery", {})
        if signal.alert_key in {"disk_percent", "storage_free_gb"}:
            return self._cleanup_disk(recovery)
        if signal.alert_key == "network_connected":
            return self._restart_network(recovery)
        return {"action": "noop", "success": False, "details": "No recovery hook defined"}

    def _cleanup_disk(self, recovery: dict[str, Any]) -> dict[str, Any]:
        max_age_days = int(recovery.get("disk_cleanup_max_age_days", 7))
        cutoff = datetime.now(timezone.utc) - timedelta(days=max_age_days)
        deleted: list[str] = []
        skipped: list[str] = []

        for raw_path in recovery.get("disk_cleanup_paths", []):
            candidate = Path(raw_path)
            path = candidate if candidate.is_absolute() else (self.project_root / candidate)
            try:
                path = path.resolve()
            except FileNotFoundError:
                skipped.append(str(path))
                continue

            if not str(path).startswith(str(self.project_root)):
                skipped.append(f"{path} (outside project root)")
                continue
            if not path.exists():
                skipped.append(f"{path} (missing)")
                continue

            for file_path in path.rglob("*"):
                if not file_path.is_file():
                    continue
                modified_at = datetime.fromtimestamp(file_path.stat().st_mtime, tz=timezone.utc)
                if modified_at <= cutoff:
                    file_path.unlink(missing_ok=True)
                    deleted.append(str(file_path))

        return {
            "action": "disk_cleanup",
            "success": True,
            "deleted_files": deleted,
            "skipped_paths": skipped,
        }

    def _restart_network(self, recovery: dict[str, Any]) -> dict[str, Any]:
        if not recovery.get("allow_network_restart", False):
            return {
                "action": "network_restart",
                "success": False,
                "details": "Network restart is disabled in configuration",
            }

        for command in (
            ["systemctl", "restart", "dhcpcd"],
            ["systemctl", "restart", "NetworkManager"],
            ["systemctl", "restart", "systemd-networkd"],
        ):
            try:
                completed = subprocess.run(
                    command,
                    check=False,
                    capture_output=True,
                    text=True,
                    timeout=10,
                    env=os.environ.copy(),
                )
            except (OSError, subprocess.SubprocessError) as exc:
                continue
            if completed.returncode == 0:
                return {"action": "network_restart", "success": True, "command": command}

        return {
            "action": "network_restart",
            "success": False,
            "details": "No network restart command succeeded",
        }
