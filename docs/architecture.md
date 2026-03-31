# Architecture

## Overview

The service is built as a FastAPI application with an internal polling runtime. The runtime collects telemetry and device inventory on a fixed interval, evaluates alert thresholds, persists state to SQLite, and exposes the current view through both REST endpoints and a server-rendered dashboard.

## Main Components

### Web Layer

- `backend/app.py` wires the FastAPI lifespan, static assets, and routes.
- `backend/routes/api.py` exposes machine-readable endpoints for metrics, devices, alerts, events, config, and service state.
- `backend/routes/pages.py` renders the dashboard and the service health page.

### Runtime Layer

- `backend/services/runtime.py` owns startup checks, periodic collection, alert reconciliation, persistence, and status summaries.
- `backend/services/telemetry.py` reads CPU load, temperature, memory, disk, uptime, and network state.
- `backend/services/devices.py` discovers cameras, serial devices, USB devices, and heartbeat status.
- `backend/services/gpio_heartbeat.py` manages the optional LED heartbeat with graceful degradation when GPIO libraries are unavailable.

### Alerting and Recovery

- `backend/services/alerts.py` maps raw telemetry to warning or critical alert signals.
- `backend/services/recovery.py` provides opt-in recovery hooks for disk pressure cleanup and network restart attempts.
- Alert transitions are persisted so the operator can inspect recent state changes, not just the current state.

### Persistence

- `backend/db.py` uses SQLite directly through the standard library.
- The database stores snapshots, active alert state, alert history, runtime events, and the merged runtime configuration.

## Data Flow

1. App startup initializes logging, the runtime, and the SQLite schema.
2. A startup self-check validates core prerequisites and records an event.
3. The runtime collects telemetry and device inventory.
4. The alert engine evaluates the current sample against configured thresholds.
5. Alert transitions are written to the database, and optional recovery hooks run on new critical conditions when enabled.
6. The latest snapshot is stored and served to the dashboard and API clients.

## Reliability Model

- The app performs a startup self-check and collects an initial snapshot before serving traffic.
- The systemd unit runs the service with `Restart=always`.
- Runtime config is persisted, so threshold changes survive restarts.
- Optional hardware is treated as inventory, not as a fatal dependency.
