"""API v1 — recommendations (Phase 13)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database.models import Recommendation
from backend.database.session import get_db

router = APIRouter(tags=["recommendations"])


@router.get("/recommendations")
def list_recommendations(limit: int = Query(50, le=200),
                         db: Session = Depends(get_db)) -> dict:
    rows = db.scalars(select(Recommendation)
                      .order_by(Recommendation.timestamp.desc())
                      .limit(limit)).all()
    return {"recommendations": [{
        "id": r.id, "timestamp": r.timestamp.isoformat(),
        "zone_id": r.zone_id, "recommendation_type": r.recommendation_type,
        "priority": r.priority, "action": r.action, "reason": r.reason,
        "expected_impact": r.expected_impact, "status": r.status,
    } for r in rows]}


class RecStatusUpdate(BaseModel):
    status: str


@router.patch("/recommendations/{rec_id}")
def update_recommendation(rec_id: int, body: RecStatusUpdate,
                          db: Session = Depends(get_db)) -> dict:
    if body.status not in ("PENDING", "ACKNOWLEDGED", "DISMISSED", "COMPLETED"):
        raise HTTPException(422, "invalid status")
    rec = db.get(Recommendation, rec_id)
    if not rec:
        raise HTTPException(404, "recommendation not found")
    rec.status = body.status
    db.commit()
    return {"id": rec.id, "status": rec.status}
