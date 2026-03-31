from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from threading import Lock
from typing import Any


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


class DatabaseStore:
    def __init__(self, db_path: str) -> None:
        self.db_path = Path(db_path).expanduser()
        self._lock = Lock()

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.db_path, check_same_thread=False)
        connection.row_factory = sqlite3.Row
        return connection

    def initialize(self) -> None:
        schema = """
        CREATE TABLE IF NOT EXISTS snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            captured_at TEXT NOT NULL,
            metrics_json TEXT NOT NULL,
            devices_json TEXT NOT NULL,
            health_status TEXT NOT NULL,
            summary_json TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS alert_states (
            alert_key TEXT PRIMARY KEY,
            source TEXT NOT NULL,
            severity TEXT NOT NULL,
            message TEXT NOT NULL,
            value REAL,
            threshold REAL,
            updated_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            alert_key TEXT NOT NULL,
            source TEXT NOT NULL,
            severity TEXT NOT NULL,
            message TEXT NOT NULL,
            value REAL,
            threshold REAL,
            metadata_json TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            level TEXT NOT NULL,
            event_type TEXT NOT NULL,
            message TEXT NOT NULL,
            metadata_json TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS configs (
            key TEXT PRIMARY KEY,
            value_json TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        """
        with self._lock, self._connect() as connection:
            connection.executescript(schema)
            connection.commit()

    def ensure_default_config(self, default_config: dict[str, Any], updated_at: str) -> None:
        with self._lock, self._connect() as connection:
            exists = connection.execute(
                "SELECT 1 FROM configs WHERE key = ?",
                ("runtime",),
            ).fetchone()
            if not exists:
                connection.execute(
                    "INSERT INTO configs (key, value_json, updated_at) VALUES (?, ?, ?)",
                    ("runtime", json.dumps(default_config), updated_at),
                )
                connection.commit()

    def get_config(self, default_config: dict[str, Any]) -> dict[str, Any]:
        with self._lock, self._connect() as connection:
            row = connection.execute(
                "SELECT value_json FROM configs WHERE key = ?",
                ("runtime",),
            ).fetchone()

        if not row:
            return default_config
        return _deep_merge(default_config, json.loads(row["value_json"]))

    def update_config(
        self,
        patch: dict[str, Any],
        default_config: dict[str, Any],
        updated_at: str,
    ) -> dict[str, Any]:
        current = self.get_config(default_config)
        merged = _deep_merge(current, patch)
        with self._lock, self._connect() as connection:
            connection.execute(
                "REPLACE INTO configs (key, value_json, updated_at) VALUES (?, ?, ?)",
                ("runtime", json.dumps(merged), updated_at),
            )
            connection.commit()
        return merged

    def save_snapshot(
        self,
        captured_at: str,
        metrics: dict[str, Any],
        devices: dict[str, Any],
        health_status: str,
        summary: dict[str, Any],
    ) -> None:
        with self._lock, self._connect() as connection:
            connection.execute(
                """
                INSERT INTO snapshots (captured_at, metrics_json, devices_json, health_status, summary_json)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    captured_at,
                    json.dumps(metrics),
                    json.dumps(devices),
                    health_status,
                    json.dumps(summary),
                ),
            )
            connection.commit()

    def get_latest_snapshot(self) -> dict[str, Any] | None:
        with self._lock, self._connect() as connection:
            row = connection.execute(
                """
                SELECT captured_at, metrics_json, devices_json, health_status, summary_json
                FROM snapshots
                ORDER BY id DESC
                LIMIT 1
                """
            ).fetchone()

        if not row:
            return None
        return {
            "captured_at": row["captured_at"],
            "metrics": json.loads(row["metrics_json"]),
            "devices": json.loads(row["devices_json"]),
            "health_status": row["health_status"],
            "summary": json.loads(row["summary_json"]),
        }

    def list_recent_alerts(self, limit: int = 25) -> list[dict[str, Any]]:
        with self._lock, self._connect() as connection:
            rows = connection.execute(
                """
                SELECT created_at, alert_key, source, severity, message, value, threshold, metadata_json
                FROM alerts
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [
            {
                "created_at": row["created_at"],
                "alert_key": row["alert_key"],
                "source": row["source"],
                "severity": row["severity"],
                "message": row["message"],
                "value": row["value"],
                "threshold": row["threshold"],
                "metadata": json.loads(row["metadata_json"]),
            }
            for row in rows
        ]

    def list_recent_events(self, limit: int = 25) -> list[dict[str, Any]]:
        with self._lock, self._connect() as connection:
            rows = connection.execute(
                """
                SELECT created_at, level, event_type, message, metadata_json
                FROM events
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [
            {
                "created_at": row["created_at"],
                "level": row["level"],
                "event_type": row["event_type"],
                "message": row["message"],
                "metadata": json.loads(row["metadata_json"]),
            }
            for row in rows
        ]

    def write_event(
        self,
        created_at: str,
        level: str,
        event_type: str,
        message: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        with self._lock, self._connect() as connection:
            connection.execute(
                """
                INSERT INTO events (created_at, level, event_type, message, metadata_json)
                VALUES (?, ?, ?, ?, ?)
                """,
                (created_at, level, event_type, message, json.dumps(metadata or {})),
            )
            connection.commit()

    def get_active_alerts(self) -> dict[str, dict[str, Any]]:
        with self._lock, self._connect() as connection:
            rows = connection.execute(
                """
                SELECT alert_key, source, severity, message, value, threshold, updated_at, metadata_json
                FROM alert_states
                ORDER BY updated_at DESC
                """
            ).fetchall()

        return {
            row["alert_key"]: {
                "alert_key": row["alert_key"],
                "source": row["source"],
                "severity": row["severity"],
                "message": row["message"],
                "value": row["value"],
                "threshold": row["threshold"],
                "updated_at": row["updated_at"],
                "metadata": json.loads(row["metadata_json"]),
            }
            for row in rows
        }

    def set_active_alert(self, signal: dict[str, Any], created_at: str) -> None:
        payload = (
            signal["alert_key"],
            signal["source"],
            signal["severity"],
            signal["message"],
            signal.get("value"),
            signal.get("threshold"),
            created_at,
            json.dumps(signal.get("metadata", {})),
        )

        with self._lock, self._connect() as connection:
            connection.execute(
                """
                REPLACE INTO alert_states
                (alert_key, source, severity, message, value, threshold, updated_at, metadata_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                payload,
            )
            connection.execute(
                """
                INSERT INTO alerts (created_at, alert_key, source, severity, message, value, threshold, metadata_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                payload,
            )
            connection.commit()

    def resolve_alert(self, alert_key: str, created_at: str, message: str, metadata: dict[str, Any]) -> None:
        with self._lock, self._connect() as connection:
            row = connection.execute(
                """
                SELECT alert_key, source, value, threshold
                FROM alert_states
                WHERE alert_key = ?
                """,
                (alert_key,),
            ).fetchone()
            if not row:
                return

            connection.execute("DELETE FROM alert_states WHERE alert_key = ?", (alert_key,))
            connection.execute(
                """
                INSERT INTO alerts (created_at, alert_key, source, severity, message, value, threshold, metadata_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    created_at,
                    row["alert_key"],
                    row["source"],
                    "resolved",
                    message,
                    row["value"],
                    row["threshold"],
                    json.dumps(metadata),
                ),
            )
            connection.commit()
