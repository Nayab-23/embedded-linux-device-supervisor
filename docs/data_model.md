# Data Model

The application uses a single SQLite database file, `data/supervisor.db`, with five tables.

## `snapshots`

Stores each polling interval result.

- `captured_at`: ISO 8601 timestamp
- `metrics_json`: serialized telemetry payload
- `devices_json`: serialized device inventory payload
- `health_status`: `ok`, `warning`, or `critical`
- `summary_json`: compact aggregate counts used by the dashboard

## `alert_states`

Stores the current active alert for each alert key.

- `alert_key`: unique identifier such as `cpu_percent`
- `source`: subsystem like `system`, `network`, or `storage`
- `severity`: `warning` or `critical`
- `message`: human-readable state description
- `value`: measured value when numeric
- `threshold`: threshold that was crossed
- `updated_at`: last transition time
- `metadata_json`: extra context including recovery results

## `alerts`

Append-only alert history.

- Includes every warning, critical, and `resolved` transition
- Used for the dashboard's recent alerts list and long-term analysis

## `events`

Append-only operational event log.

- Startup self-check results
- Alert transitions and recoveries
- Configuration updates

## `configs`

Persists the runtime configuration as JSON.

- The active key is `runtime`
- Environment defaults are merged with the stored JSON document at startup and on each update
