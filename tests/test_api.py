from __future__ import annotations

from fastapi.testclient import TestClient

from backend.app import create_app


def test_api_and_pages_smoke(settings) -> None:
    app = create_app(settings=settings, start_background_tasks=False)

    with TestClient(app) as client:
        summary = client.get("/api/summary")
        assert summary.status_code == 200
        body = summary.json()
        assert "metrics" in body
        assert "devices" in body
        assert "health" in body

        config = client.get("/api/config")
        assert config.status_code == 200
        assert config.json()["poll_interval_seconds"] == 30

        update = client.put("/api/config", json={"poll_interval_seconds": 15})
        assert update.status_code == 200
        assert update.json()["poll_interval_seconds"] == 15

        dashboard = client.get("/")
        assert dashboard.status_code == 200
        assert "Operations Dashboard" in dashboard.text

        service_page = client.get("/service")
        assert service_page.status_code == 200
        assert "Service Health" in service_page.text
