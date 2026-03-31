from __future__ import annotations

import os
import socket
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import psutil


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_uptime_seconds() -> float:
    uptime_file = Path("/proc/uptime")
    if uptime_file.exists():
        raw = uptime_file.read_text(encoding="utf-8").split()
        return float(raw[0])
    return max(0.0, datetime.now(timezone.utc).timestamp() - psutil.boot_time())


def _read_cpu_temperature_c() -> float | None:
    try:
        temperatures = psutil.sensors_temperatures()
    except Exception:
        temperatures = {}

    for key in ("cpu_thermal", "coretemp", "soc_thermal"):
        entries = temperatures.get(key)
        if entries:
            return float(entries[0].current)

    thermal_zone = Path("/sys/class/thermal/thermal_zone0/temp")
    if thermal_zone.exists():
        raw = thermal_zone.read_text(encoding="utf-8").strip()
        if raw:
            return float(raw) / 1000.0
    return None


def _default_route() -> str | None:
    try:
        output = subprocess.run(
            ["ip", "route", "show", "default"],
            check=False,
            capture_output=True,
            text=True,
            timeout=2,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None

    if not output:
        return None
    return output.splitlines()[0]


def _network_summary() -> dict[str, object]:
    stats = psutil.net_if_stats()
    addrs = psutil.net_if_addrs()
    interfaces: list[dict[str, object]] = []
    connected = False

    for name in sorted(stats):
        if name == "lo":
            continue
        stat = stats[name]
        iface_addrs = []
        for addr in addrs.get(name, []):
            if addr.family in {socket.AF_INET, socket.AF_INET6}:
                iface_addrs.append(addr.address)
        if stat.isup and iface_addrs:
            connected = True
        interfaces.append(
            {
                "name": name,
                "is_up": stat.isup,
                "speed_mbps": stat.speed,
                "mtu": stat.mtu,
                "addresses": iface_addrs,
            }
        )

    return {
        "connected": connected,
        "hostname": socket.gethostname(),
        "default_route": _default_route(),
        "interfaces": interfaces,
    }


class TelemetryCollector:
    """Collect host-level telemetry from the Raspberry Pi."""

    def __init__(self, root_path: str = "/") -> None:
        self.root_path = root_path
        # Prime psutil's CPU percentage sampler so the first real reading is meaningful.
        psutil.cpu_percent(interval=None)

    def collect(self) -> dict[str, object]:
        disk = psutil.disk_usage(self.root_path)
        memory = psutil.virtual_memory()
        load1, load5, load15 = os.getloadavg()
        cpu_temp_c = _read_cpu_temperature_c()
        uptime_seconds = _read_uptime_seconds()

        return {
            "captured_at": _iso_now(),
            "cpu_percent": round(psutil.cpu_percent(interval=0.1), 2),
            "cpu_temp_c": round(cpu_temp_c, 2) if cpu_temp_c is not None else None,
            "load_average": {"1m": load1, "5m": load5, "15m": load15},
            "memory": {
                "percent": round(memory.percent, 2),
                "used_bytes": memory.used,
                "available_bytes": memory.available,
                "total_bytes": memory.total,
            },
            "disk": {
                "path": self.root_path,
                "percent": round(disk.percent, 2),
                "used_bytes": disk.used,
                "free_bytes": disk.free,
                "total_bytes": disk.total,
                "free_gb": round(disk.free / (1024**3), 2),
            },
            "uptime_seconds": round(uptime_seconds, 2),
            "network": _network_summary(),
        }
