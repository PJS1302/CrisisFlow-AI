"""API v1 — analytics + predictions + model performance (Phases 5, 13, 18)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.analytics.engine import summary as analytics_summary
from backend.api.v1.deps import get_orchestrator
from fastapi import Depends
from backend.ml.registry import get_registry
from backend.database.session import get_db
from backend.services.orchestrator import Orchestrator

router = APIRouter(tags=["analytics"])


@router.get("/analytics/summary")
def analytics(days: float = Query(3, le=30), db: Session = Depends(get_db)) -> dict:
    return analytics_summary(db, days=days)


@router.get("/predictions")
def predictions(zone_id: str | None = None,
                orch: Orchestrator = Depends(get_orchestrator)) -> dict:
    snap = orch.snapshot()
    zones = snap["zones"]
    if zone_id:
        zones = [z for z in zones if z["zone_id"] == zone_id.upper()]
    out = []
    for z in zones:
        out.append({
            "zone_id": z["zone_id"], "name": z["name"],
            "congestion": z["predictions"].get("congestion", {}),
            "demand": z["predictions"].get("demand", {}),
            "risk": z["risk"],
        })
    return {"predictions": out, "model_trained": orch.registry.trained}


@router.get("/risk")
def risk(orch: Orchestrator = Depends(get_orchestrator)) -> dict:
    snap = orch.snapshot()
    return {"zones": [{"zone_id": z["zone_id"], "name": z["name"],
                       "risk": z["risk"]} for z in snap["zones"]],
            "weights": orch.risk_weights,
            "disclaimer": snap["disclaimer"]}


@router.get("/model/performance")
def model_performance() -> dict:
    registry = get_registry()
    if not registry.metrics:
        return {"trained": False,
                "note": "No trained artifacts found. Run: python scripts/train_models.py"}
    return {"trained": True, **registry.metrics}
