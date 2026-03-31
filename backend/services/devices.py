from __future__ import annotations

import glob
import os
import subprocess
from pathlib import Path


def _run_command(command: list[str], timeout: int = 4) -> tuple[int, str, str]:
    try:
        completed = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return 1, "", str(exc)
    return completed.returncode, completed.stdout.strip(), completed.stderr.strip()


def _parse_lsusb_line(line: str) -> dict[str, str]:
    left, _, description = line.partition("ID ")
    bus_parts = left.split()
    usb_id, _, name = description.partition(" ")
    return {
        "bus": bus_parts[1] if len(bus_parts) > 1 else "",
        "device": bus_parts[3].rstrip(":") if len(bus_parts) > 3 else "",
        "id": usb_id.strip(),
        "description": name.strip(),
        "raw": line,
    }


class DeviceDetector:
    """Discover optional peripherals without failing when they are absent."""

    def detect_camera(self) -> dict[str, object]:
        tool = None
        for candidate in ("rpicam-hello", "libcamera-hello"):
            if shutil_which(candidate):
                tool = candidate
                break

        video_nodes = sorted(glob.glob("/dev/video*"))
        if tool is None:
            return {
                "present": bool(video_nodes),
                "tool": None,
                "details": "No Raspberry Pi camera utility found",
                "video_nodes": video_nodes,
            }

        code, stdout, stderr = _run_command([tool, "--list-cameras"])
        raw = stdout or stderr
        present = code == 0 and "No cameras available!" not in raw and bool(raw.strip())
        details = raw if raw else "Camera probe returned no output"
        return {
            "present": present,
            "tool": tool,
            "details": details,
            "video_nodes": video_nodes,
        }

    def detect_serial_devices(self) -> dict[str, object]:
        patterns = ["/dev/ttyACM*", "/dev/ttyUSB*", "/dev/ttyAMA*", "/dev/ttyS*"]
        devices = []
        for pattern in patterns:
            for device in sorted(glob.glob(pattern)):
                path = Path(device)
                devices.append(
                    {
                        "path": device,
                        "exists": path.exists(),
                        "symlink_target": os.path.realpath(device) if path.exists() else None,
                    }
                )
        return {"present": bool(devices), "count": len(devices), "devices": devices}

    def detect_usb_devices(self) -> dict[str, object]:
        if not shutil_which("lsusb"):
            return {
                "present": False,
                "count": 0,
                "devices": [],
                "details": "lsusb not installed",
            }

        code, stdout, stderr = _run_command(["lsusb"])
        if code != 0:
            return {
                "present": False,
                "count": 0,
                "devices": [],
                "details": stderr or "lsusb failed",
            }

        devices = [_parse_lsusb_line(line) for line in stdout.splitlines() if line.strip()]
        return {"present": bool(devices), "count": len(devices), "devices": devices}

    def collect(self, gpio_status: dict[str, object] | None = None) -> dict[str, object]:
        return {
            "camera": self.detect_camera(),
            "serial": self.detect_serial_devices(),
            "usb": self.detect_usb_devices(),
            "gpio_heartbeat": gpio_status or {"enabled": False, "available": False, "driver": "disabled"},
        }


def shutil_which(command: str) -> str | None:
    for directory in os.getenv("PATH", "").split(os.pathsep):
        candidate = Path(directory) / command
        if candidate.exists() and os.access(candidate, os.X_OK):
            return str(candidate)
    return None
