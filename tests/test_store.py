from __future__ import annotations

from backend.db import DatabaseStore


def test_store_persists_snapshots_and_alerts(tmp_path) -> None:
    db = DatabaseStore(str(tmp_path / "supervisor.db"))
    db.initialize()
    db.ensure_default_config({"poll_interval_seconds": 10}, updated_at="2026-03-30T00:00:00+00:00")

    db.save_snapshot(
        captured_at="2026-03-30T00:00:00+00:00",
        metrics={"cpu_percent": 20},
        devices={"serial": {"count": 0}},
        health_status="ok",
        summary={"status": "ok"},
    )

    latest = db.get_latest_snapshot()
    assert latest is not None
    assert latest["metrics"]["cpu_percent"] == 20

    db.set_active_alert(
        {
            "alert_key": "cpu_percent",
            "source": "system",
            "severity": "warning",
            "message": "CPU usage is high",
            "value": 85,
            "threshold": 75,
            "metadata": {"test": True},
        },
        created_at="2026-03-30T00:01:00+00:00",
    )

    active = db.get_active_alerts()
    assert active["cpu_percent"]["severity"] == "warning"

    db.resolve_alert(
        alert_key="cpu_percent",
        created_at="2026-03-30T00:02:00+00:00",
        message="cpu_percent recovered",
        metadata={"resolved": True},
    )

    assert db.get_active_alerts() == {}
    assert db.list_recent_alerts(limit=5)[0]["severity"] == "resolved"
