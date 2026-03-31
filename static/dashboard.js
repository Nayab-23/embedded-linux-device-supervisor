const page = document.body.dataset.page || "dashboard";

const formatTimestamp = (value) => {
  if (!value) return "n/a";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString();
};

const formatDuration = (seconds) => {
  if (seconds == null) return "n/a";
  const total = Math.round(seconds);
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  return `${hours}h ${minutes}m`;
};

const formatList = (entries, renderItem) => {
  if (!entries || entries.length === 0) {
    return `<div class="list-item muted">No entries</div>`;
  }
  return entries.map(renderItem).join("");
};

async function fetchJson(url) {
  const response = await fetch(url);
  if (!response.ok) {
    throw new Error(`Request failed: ${response.status}`);
  }
  return response.json();
}

function renderDashboard(summary) {
  document.getElementById("overall-status").textContent = summary.health.status.toUpperCase();
  document.getElementById("last-snapshot").textContent = formatTimestamp(summary.captured_at);
  document.getElementById("active-alert-count").textContent = String(summary.health.active_alert_count);
  document.getElementById("service-started").textContent = formatTimestamp(summary.service.service_started_at);

  document.getElementById("metric-cpu").textContent = `${summary.metrics.cpu_percent}%`;
  document.getElementById("metric-temp").textContent = summary.metrics.cpu_temp_c == null ? "n/a" : `${summary.metrics.cpu_temp_c} C`;
  document.getElementById("metric-memory").textContent = `${summary.metrics.memory.percent}%`;
  document.getElementById("metric-disk").textContent = `${summary.metrics.disk.percent}%`;
  document.getElementById("metric-free").textContent = `${summary.metrics.disk.free_gb} GB`;
  document.getElementById("metric-uptime").textContent = formatDuration(summary.metrics.uptime_seconds);

  const camera = summary.devices.camera;
  document.getElementById("camera-status").textContent = camera.present ? "Present" : "Not Present";
  document.getElementById("camera-details").textContent = camera.tool ? `${camera.tool}: ${camera.details}` : camera.details;

  const serial = summary.devices.serial;
  document.getElementById("serial-count").textContent = `${serial.count}`;
  document.getElementById("serial-details").textContent = serial.present
    ? serial.devices.map((device) => device.path).join(", ")
    : "No /dev/tty* peripherals detected";

  const usb = summary.devices.usb;
  document.getElementById("usb-count").textContent = `${usb.count}`;
  document.getElementById("usb-details").textContent = usb.present
    ? usb.devices.slice(0, 3).map((device) => device.description || device.id).join(" | ")
    : usb.details || "No USB devices detected";

  const network = summary.metrics.network;
  document.getElementById("network-status").textContent = network.connected ? "Connected" : "Offline";
  document.getElementById("network-details").textContent = network.default_route || "No default route";

  document.getElementById("recent-alerts").innerHTML = formatList(summary.alerts.recent, (alert) => `
    <div class="list-item ${alert.severity}">
      <div>
        <strong>${alert.severity.toUpperCase()}</strong>
        <span>${alert.message}</span>
      </div>
      <small>${formatTimestamp(alert.created_at)}</small>
    </div>
  `);

  document.getElementById("recent-events").innerHTML = formatList(summary.alerts.recent_events, (event) => `
    <div class="list-item ${event.level}">
      <div>
        <strong>${event.event_type}</strong>
        <span>${event.message}</span>
      </div>
      <small>${formatTimestamp(event.created_at)}</small>
    </div>
  `);
}

function renderService(service, health, config) {
  document.getElementById("svc-name").textContent = service.service_name;
  document.getElementById("svc-health").textContent = service.health_status.toUpperCase();
  document.getElementById("svc-poll").textContent = `${service.poll_interval_seconds}s`;
  document.getElementById("svc-db").textContent = service.database_path;
  document.getElementById("svc-collection").textContent = formatTimestamp(service.last_collection_at);
  document.getElementById("svc-gpio").textContent = `${service.gpio_heartbeat.driver} (${service.gpio_heartbeat.state})`;
  document.getElementById("self-check").textContent = JSON.stringify(service.self_check, null, 2);
  document.getElementById("service-config").textContent = JSON.stringify(config, null, 2);

  document.getElementById("service-alerts").innerHTML = formatList(health.active_alerts, (alert) => `
    <div class="list-item ${alert.severity}">
      <div>
        <strong>${alert.alert_key}</strong>
        <span>${alert.message}</span>
      </div>
      <small>${formatTimestamp(alert.updated_at)}</small>
    </div>
  `);
}

async function refresh() {
  if (page === "dashboard") {
    const summary = await fetchJson("/api/summary");
    renderDashboard(summary);
    return;
  }

  const [service, health, config] = await Promise.all([
    fetchJson("/api/service"),
    fetchJson("/api/health"),
    fetchJson("/api/config"),
  ]);
  renderService(service, health, config);
}

refresh().catch((error) => console.error(error));
setInterval(() => {
  refresh().catch((error) => console.error(error));
}, 5000);
