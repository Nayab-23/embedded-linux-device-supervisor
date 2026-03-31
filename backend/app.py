from __future__ import annotations

from fastapi import FastAPI

from backend.core.config import Settings
from backend.core.logging import configure_logging


def create_app(settings: Settings | None = None) -> FastAPI:
    configure_logging()
    app = FastAPI(title="Embedded Linux Device Supervisor", version="0.1.0")
    app.state.settings = settings or Settings.from_env()

    @app.get("/healthz")
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
