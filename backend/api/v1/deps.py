"""API v1 — shared dependencies."""

from __future__ import annotations

from fastapi import HTTPException, Request

from backend.services.orchestrator import Orchestrator


def get_orchestrator(request: Request) -> Orchestrator:
    orch = getattr(request.app.state, "orchestrator", None)
    if orch is None:
        raise HTTPException(status_code=503,
                            detail="Simulation orchestrator not initialised")
    return orch
