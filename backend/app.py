from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from backend.core.config import Settings
from backend.core.logging import configure_logging
from backend.routes.api import router as api_router
from backend.routes.pages import router as page_router
from backend.services.runtime import SupervisorRuntime


def create_app(settings: Settings | None = None, *, start_background_tasks: bool = True) -> FastAPI:
    configure_logging()
    resolved_settings = settings or Settings.from_env()
    runtime = SupervisorRuntime(resolved_settings, start_background_tasks=start_background_tasks)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.runtime = runtime
        app.state.settings = resolved_settings
        await runtime.start()
        try:
            yield
        finally:
            await runtime.stop()

    app = FastAPI(
        title="Embedded Linux Device Supervisor",
        version="0.1.0",
        lifespan=lifespan,
    )
    project_root = Path(__file__).resolve().parents[1]
    app.mount("/static", StaticFiles(directory=str(project_root / "static")), name="static")
    app.include_router(api_router)
    app.include_router(page_router)

    @app.get("/healthz")
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
