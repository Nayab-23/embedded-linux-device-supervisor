# Embedded Linux Device Supervisor

`embedded-linux-device-supervisor` is a production-style Raspberry Pi monitoring service built with FastAPI, SQLite, and a lightweight live dashboard. It collects system telemetry, inventories attached devices, records alert transitions, exposes a local API, and is packaged for systemd deployment.

## Feature Set

- System telemetry:
  - CPU load and temperature
  - memory and disk usage
  - uptime
  - network interface state and default route
- Peripheral monitoring:
  - Raspberry Pi camera detection
  - serial device discovery under `/dev/tty*`
  - USB inventory via `lsusb`
  - optional GPIO heartbeat LED
- Alerting:
  - warning and critical thresholds
  - recent alerts and event history
  - persisted state transitions
  - opt-in recovery hooks for disk cleanup and network restart attempts
- Local operations surface:
  - REST API under `/api/*`
  - dashboard at `/`
  - dedicated service health page at `/service`
- Reliability:
  - startup self-check
  - structured JSON logging
  - systemd unit with automatic restart

## Architecture

- `backend/`: FastAPI app, runtime, collectors, alert engine, and SQLite store
- `templates/`: dashboard and service-health templates
- `static/`: CSS and polling JavaScript
- `systemd/`: deployment-ready unit file
- `docs/`: architecture, data model, deployment notes, and resume bullets
- `tests/`: pytest coverage for core service behavior
- `scripts/`: Pi setup, run, and deployment helpers

Detailed design docs:

- [`docs/architecture.md`](docs/architecture.md)
- [`docs/data_model.md`](docs/data_model.md)
- [`docs/deployment.md`](docs/deployment.md)
- [`docs/resume_bullets.md`](docs/resume_bullets.md)

## Quick Start on the Raspberry Pi

```bash
cd /home/nayab/embedded-monthly-builds/embedded-monthly-builds/projects/embedded-linux-device-supervisor
cp .env.example .env
./scripts/setup_venv.sh
./scripts/run_prod.sh
```

Then open:

- Dashboard: `http://127.0.0.1:8000/`
- Service page: `http://127.0.0.1:8000/service`
- API summary: `http://127.0.0.1:8000/api/summary`

## API Endpoints

- `GET /api/summary`
- `GET /api/metrics`
- `GET /api/health`
- `GET /api/devices`
- `GET /api/alerts`
- `GET /api/events`
- `GET /api/config`
- `PUT /api/config`
- `GET /api/service`

## Developer Workflow

```bash
make install
make test
make run
```

## systemd Commands

```bash
sudo cp systemd/embedded-linux-device-supervisor.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable embedded-linux-device-supervisor.service
sudo systemctl start embedded-linux-device-supervisor.service
sudo systemctl status embedded-linux-device-supervisor.service --no-pager
```

## Notes on Optional Hardware

- If no camera is present, the service reports `not present` and keeps running.
- If no serial devices are attached, the device inventory remains empty without raising errors.
- GPIO heartbeat support is optional and disabled unless configured.
