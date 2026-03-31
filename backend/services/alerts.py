from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(slots=True)
class AlertSignal:
    alert_key: str
    source: str
    severity: str
    message: str
    value: float | None = None
    threshold: float | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class AlertEngine:
    def evaluate(self, telemetry: dict[str, Any], devices: dict[str, Any], config: dict[str, Any]) -> list[AlertSignal]:
        thresholds = config["thresholds"]
        signals: list[AlertSignal] = []

        self._check_high(
            signals,
            alert_key="cpu_percent",
            source="system",
            value=float(telemetry["cpu_percent"]),
            warning=float(thresholds["cpu_percent_warning"]),
            critical=float(thresholds["cpu_percent_critical"]),
            label="CPU usage",
            unit="%",
        )
        self._check_high(
            signals,
            alert_key="memory_percent",
            source="system",
            value=float(telemetry["memory"]["percent"]),
            warning=float(thresholds["memory_percent_warning"]),
            critical=float(thresholds["memory_percent_critical"]),
            label="Memory usage",
            unit="%",
        )
        self._check_high(
            signals,
            alert_key="disk_percent",
            source="system",
            value=float(telemetry["disk"]["percent"]),
            warning=float(thresholds["disk_percent_warning"]),
            critical=float(thresholds["disk_percent_critical"]),
            label="Disk usage",
            unit="%",
        )

        cpu_temp_c = telemetry.get("cpu_temp_c")
        if cpu_temp_c is not None:
            self._check_high(
                signals,
                alert_key="cpu_temp_c",
                source="system",
                value=float(cpu_temp_c),
                warning=float(thresholds["cpu_temp_warning_c"]),
                critical=float(thresholds["cpu_temp_critical_c"]),
                label="CPU temperature",
                unit="C",
            )

        self._check_low(
            signals,
            alert_key="storage_free_gb",
            source="storage",
            value=float(telemetry["disk"]["free_gb"]),
            warning=float(thresholds["storage_free_warning_gb"]),
            critical=float(thresholds["storage_free_critical_gb"]),
            label="Free storage",
            unit="GB",
        )

        network = telemetry["network"]
        if not network["connected"]:
            signals.append(
                AlertSignal(
                    alert_key="network_connected",
                    source="network",
                    severity="critical",
                    message="No active non-loopback network interface detected",
                    metadata={"default_route": network.get("default_route")},
                )
            )

        return signals

    def overall_status(self, signals: list[AlertSignal]) -> str:
        severities = {signal.severity for signal in signals}
        if "critical" in severities:
            return "critical"
        if "warning" in severities:
            return "warning"
        return "ok"

    def _check_high(
        self,
        signals: list[AlertSignal],
        *,
        alert_key: str,
        source: str,
        value: float,
        warning: float,
        critical: float,
        label: str,
        unit: str,
    ) -> None:
        if value >= critical:
            severity = "critical"
            threshold = critical
        elif value >= warning:
            severity = "warning"
            threshold = warning
        else:
            return

        signals.append(
            AlertSignal(
                alert_key=alert_key,
                source=source,
                severity=severity,
                message=f"{label} is {value:.2f}{unit}, threshold {threshold:.2f}{unit}",
                value=value,
                threshold=threshold,
            )
        )

    def _check_low(
        self,
        signals: list[AlertSignal],
        *,
        alert_key: str,
        source: str,
        value: float,
        warning: float,
        critical: float,
        label: str,
        unit: str,
    ) -> None:
        if value <= critical:
            severity = "critical"
            threshold = critical
        elif value <= warning:
            severity = "warning"
            threshold = warning
        else:
            return

        signals.append(
            AlertSignal(
                alert_key=alert_key,
                source=source,
                severity=severity,
                message=f"{label} is {value:.2f}{unit}, threshold {threshold:.2f}{unit}",
                value=value,
                threshold=threshold,
            )
        )
