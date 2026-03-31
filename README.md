# Embedded Linux Device Supervisor

Production-style Raspberry Pi supervisor service for telemetry collection, peripheral monitoring, alerting, local APIs, and a lightweight operations dashboard.

## Planned Features

- FastAPI backend with SQLite persistence
- Device and peripheral inventory
- Alert and recovery engine
- Live local dashboard
- systemd deployment assets
- Tests for core logic

## Development

```bash
make install
make run
```

## Repository Layout

- `backend/`: application code
- `templates/`: server-rendered dashboard templates
- `static/`: frontend assets
- `systemd/`: deployment units
- `docs/`: architecture and operations documentation
- `tests/`: pytest coverage for core logic
- `scripts/`: setup and run helpers
