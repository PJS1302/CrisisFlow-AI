"""API v1 — data routers (Phase 13)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.api.v1.deps import get_orchestrator
from backend.core.constants import ZONES
from backend.database.models import EmergencyEvent, RoadIncident
from backend.database.session import get_db
from backend.services.orchestrator import Orchestrator

router = APIRouter(tags=["data"])


@router.get("/zones")
def zones() -> dict:
    return {"zones": ZONES}


@router.get("/emergencies")
def emergencies(status: str | None = None, limit: int = Query(50, le=500),
                db: Session = Depends(get_db)) -> dict:
    q = select(EmergencyEvent).order_by(EmergencyEvent.timestamp.desc()).limit(limit)
    if status:
        q = q.where(EmergencyEvent.status == status)
    rows = db.scalars(q).all()
    return {"emergencies": [{
        "id": r.id, "timestamp": r.timestamp.isoformat(), "zone_id": r.zone_id,
        "event_type": r.event_type, "severity": r.severity,
        "latitude": r.latitude, "longitude": r.longitude, "status": r.status,
    } for r in rows]}


@router.get("/incidents")
def incidents(active: bool = True, limit: int = Query(100, le=500),
              db: Session = Depends(get_db),
              orch: Orchestrator = Depends(get_orchestrator)) -> dict:
    if active:
        return {"incidents": [{
            "id": i.id, "zone_id": i.zone_id, "type": i.incident_type,
            "severity": i.severity, "status": i.status,
            "started_at": i.started_at.isoformat(),
            "ends_at": i.ends_at.isoformat(), "blockage": i.blockage,
        } for i in orch.state.active_incidents()]}
    q = select(RoadIncident).order_by(RoadIncident.timestamp.desc()).limit(limit)
    rows = db.scalars(q).all()
    return {"incidents": [{
        "id": r.id, "timestamp": r.timestamp.isoformat(), "zone_id": r.zone_id,
        "type": r.incident_type, "severity": r.severity, "status": r.status,
    } for r in rows]}


@router.get("/resources")
def resources(orch: Orchestrator = Depends(get_orchestrator)) -> dict:
    hospitals = [{
        "id": h.id, "name": h.name, "zone_id": h.zone_id,
        "total_beds": h.total_beds, "occupied_beds": h.occupied_beds,
        "emergency_capacity": h.emergency_capacity,
        "emergency_occupancy": h.emergency_occupancy,
        "occupancy_ratio": round(h.emergency_occupancy / max(h.emergency_capacity, 1), 3),
    } for h in orch.state.hospitals]
    ambulances = [{"code": a.code, "zone_id": a.home_zone, "status": a.status,
                   "lat": round(a.lat, 5), "lng": round(a.lng, 5),
                   "available": a.status == "AVAILABLE"}
                  for a in orch.state.ambulances]
    return {"hospitals": hospitals, "ambulances": ambulances}


@router.get("/overview")
def overview(orch: Orchestrator = Depends(get_orchestrator)) -> dict:
    return orch.snapshot()
