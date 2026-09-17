"""CrisisFlow AI — FastAPI application entry point.

Run from the repository root:
    uvicorn backend.main:app --reload --port 8000
Interactive API docs: http://localhost:8000/docs
"""

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend import __version__
from backend.api.v1 import api_v1_router
from backend.api.v1.ws import router as ws_router
from backend.core.config import get_settings
from backend.core.logging import configure_logging
from backend.database.session import check_database_connection
from backend.services.orchestrator import Orchestrator

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    configure_logging(settings.log_level)
    logging.getLogger(__name__).info("CrisisFlow AI %s starting", __version__)

    orch = Orchestrator()
    app.state.orchestrator = orch
    app.state.hub = orch.hub
    if settings.environment != "test":
        await orch.start()   # init_db + background simulation loop
    else:
        from backend.database.init_db import init_db
        init_db()
    yield
    await orch.stop()
    logging.getLogger(__name__).info("CrisisFlow AI shutting down")


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        description=(
            "Real-Time Data & AI Decision Intelligence Platform. "
            "Decision-support prototype — risk scores are not "
            "scientifically or medically validated."
        ),
        lifespan=lifespan,
    )

    origins = settings.cors_origins_list or ["*"]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials="*" not in origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_v1_router, prefix=settings.api_v1_prefix)
    app.include_router(ws_router)  # /ws at app root (matches proxies)

    @app.get("/", tags=["system"])
    def root() -> dict:
        return {
            "app": settings.app_name,
            "version": __version__,
            "environment": settings.environment,
            "health": f"{settings.api_v1_prefix}/health",
            "docs": "/docs",
        }

    return app


app = create_app()
