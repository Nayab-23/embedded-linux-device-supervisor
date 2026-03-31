from __future__ import annotations

from backend.services.alerts import AlertEngine


def test_alert_engine_raises_warning_and_critical() -> None:
    engine = AlertEngine()
    config = {
        "thresholds": {
            "cpu_percent_warning": 75,
            "cpu_percent_critical": 90,
            "memory_percent_warning": 75,
            "memory_percent_critical": 90,
            "disk_percent_warning": 80,
            "disk_percent_critical": 92,
            "cpu_temp_warning_c": 70,
            "cpu_temp_critical_c": 82,
            "storage_free_warning_gb": 2,
            "storage_free_critical_gb": 1,
        }
    }
    telemetry = {
        "cpu_percent": 95,
        "cpu_temp_c": 84,
        "memory": {"percent": 82},
        "disk": {"percent": 70, "free_gb": 0.8},
        "network": {"connected": False},
    }
    devices = {
        "camera": {"present": False},
        "serial": {"count": 0},
        "usb": {"count": 0},
    }

    signals = engine.evaluate(telemetry, devices, config)
    keys = {signal.alert_key: signal for signal in signals}

    assert keys["cpu_percent"].severity == "critical"
    assert keys["memory_percent"].severity == "warning"
    assert keys["cpu_temp_c"].severity == "critical"
    assert keys["storage_free_gb"].severity == "critical"
    assert keys["network_connected"].severity == "critical"
    assert engine.overall_status(signals) == "critical"
