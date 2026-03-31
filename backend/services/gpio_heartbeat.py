from __future__ import annotations

from datetime import datetime, timezone

from backend.core.config import HeartbeatSettings


class GPIOHeartbeat:
    """Optional GPIO LED heartbeat that degrades gracefully when unavailable."""

    def __init__(self, settings: HeartbeatSettings) -> None:
        self.settings = settings
        self.available = False
        self.enabled = settings.enabled and settings.pin is not None
        self.driver = "disabled"
        self.pin = settings.pin
        self.state = False
        self.last_tick_at: str | None = None
        self._gpio = None
        self._line = None

        if not self.enabled:
            return

        if self._setup_gpiod():
            return
        self._setup_rpigpio()

    def _setup_gpiod(self) -> bool:
        try:
            import gpiod  # type: ignore
        except ImportError:
            return False

        try:
            chip = gpiod.Chip("gpiochip4")
            line = chip.get_line(self.pin)
            line.request(consumer="embedded-linux-device-supervisor", type=gpiod.LINE_REQ_DIR_OUT)
        except Exception:
            return False

        self._gpio = chip
        self._line = line
        self.available = True
        self.driver = "gpiod"
        return True

    def _setup_rpigpio(self) -> None:
        try:
            import RPi.GPIO as gpio  # type: ignore
        except ImportError:
            self.driver = "unavailable"
            return

        try:
            gpio.setwarnings(False)
            gpio.setmode(gpio.BCM)
            gpio.setup(self.pin, gpio.OUT)
        except Exception:
            self.driver = "unavailable"
            return

        self._gpio = gpio
        self.available = True
        self.driver = "RPi.GPIO"

    def tick(self) -> None:
        if not (self.enabled and self.available):
            return

        self.state = not self.state
        self.last_tick_at = datetime.now(timezone.utc).isoformat()

        if self.driver == "gpiod" and self._line is not None:
            self._line.set_value(1 if self.state else 0)
        elif self.driver == "RPi.GPIO" and self._gpio is not None:
            self._gpio.output(self.pin, self._gpio.HIGH if self.state else self._gpio.LOW)

    def snapshot(self) -> dict[str, object]:
        return {
            "enabled": self.enabled,
            "available": self.available,
            "driver": self.driver,
            "pin": self.pin,
            "state": "high" if self.state else "low",
            "last_tick_at": self.last_tick_at,
        }

    def cleanup(self) -> None:
        if self.driver == "gpiod" and self._line is not None:
            try:
                self._line.release()
            except Exception:
                pass
        elif self.driver == "RPi.GPIO" and self._gpio is not None:
            try:
                self._gpio.cleanup(self.pin)
            except Exception:
                pass
