"""API v1 — simulation control: what-if, scenarios, manual tick (Phases 17, 3)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from backend.api.v1.deps import get_orchestrator
from backend.services.orchestrator import Orchestrator
from backend.services.simulation_service import whatif
from backend.simulator import scenarios as scenario_mod
from pydantic import BaseModel, Field

router = APIRouter(prefix="/simulation", tags=["simulation"])


class WhatIfRequest(BaseModel):
    rain_pct: float = 0.0
    traffic_pct: float = 0.0
    closures: int = 0
    demand_pct: float = 0.0
    zone_id: str | None = Field(default=None, pattern=r"^[A-F]$")


class ScenarioRequest(BaseModel):
    name: str
    zone_id: str | None = Field(default=None, pattern=r"^[A-F]$")


@router.post("/whatif")
def simulation_whatif(body: WhatIfRequest,
                      orch: Orchestrator = Depends(get_orchestrator)) -> dict:
    return whatif(orch, body.rain_pct, body.traffic_pct, body.closures,
                  body.demand_pct, body.zone_id)


@router.post("/scenario")
def simulation_scenario(body: ScenarioRequest,
                        orch: Orchestrator = Depends(get_orchestrator)) -> dict:
    if body.name not in scenario_mod.SCENARIO_NAMES:
        raise HTTPException(422, f"name must be one of {scenario_mod.SCENARIO_NAMES}")
    result = scenario_mod.apply(orch.state, body.name, body.zone_id)
    # run one cycle immediately so the effect is visible right away
    summary = orch.cycle()
    return {"injected": result, "cycle_summary": summary}


@router.post("/tick")
def simulation_tick(cycles: int = 1,
                    orch: Orchestrator = Depends(get_orchestrator)) -> dict:
    """Manually advance the pipeline (tests, demos, debugging)."""
    cycles = max(1, min(cycles, 60))
    summaries = [orch.cycle() for _ in range(cycles)]
    return {"ran": len(summaries), "last": summaries[-1]}
