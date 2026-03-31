from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from backend.core.config import Settings
from backend.core.logging import configure_logging
from backend.routes.api import router as api_router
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
    app.include_router(api_router)

    @app.get("/healthz")
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/")
    async def root() -> dict[str, str]:
        return {"message": "Embedded Linux Device Supervisor"}

    return app


app = create_app()
