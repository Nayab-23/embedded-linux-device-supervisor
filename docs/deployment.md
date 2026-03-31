# Deployment

## Raspberry Pi Setup

```bash
cd /home/nayab/embedded-monthly-builds/embedded-monthly-builds/projects/embedded-linux-device-supervisor
cp .env.example .env
./scripts/setup_venv.sh
```

## Run Locally

```bash
./scripts/run_prod.sh
```

The dashboard is available at `http://127.0.0.1:8000/` and the API summary at `http://127.0.0.1:8000/api/summary`.

## systemd Installation

```bash
sudo cp systemd/embedded-linux-device-supervisor.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable embedded-linux-device-supervisor.service
sudo systemctl start embedded-linux-device-supervisor.service
```

Inspect logs with:

```bash
journalctl -u embedded-linux-device-supervisor.service -f
```

## Recovery Hooks

Recovery actions are disabled by default. To enable them, edit `.env`:

- `ELS_RECOVERY_AUTO_EXECUTE=true`
- `ELS_RECOVERY_ALLOW_NETWORK_RESTART=true` if you want the service to attempt network service restarts
- `ELS_RECOVERY_DISK_PATHS=./tmp` to constrain cleanup to safe directories inside the project

Keep recovery paths narrow. Disk cleanup only deletes files older than the configured age and only within the project directory.
