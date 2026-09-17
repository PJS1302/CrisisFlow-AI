"""API v1 — grounded AI assistant (Phase 19)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from backend.api.v1.deps import get_orchestrator
from backend.services import assistant as assistant_svc
from backend.services.orchestrator import Orchestrator

router = APIRouter(tags=["assistant"])


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=300)


@router.post("/assistant/ask")
def assistant_ask(body: AskRequest,
                  orch: Orchestrator = Depends(get_orchestrator)) -> dict:
    from backend.services.simulation_service import whatif

    def _whatif(**kw: dict) -> dict:
        return whatif(orch, **kw)

    result = assistant_svc.answer(body.question, orch.snapshot(), whatif_fn=_whatif)
    result["llm_mode"] = assistant_svc.llm_answer_available()
    return result
