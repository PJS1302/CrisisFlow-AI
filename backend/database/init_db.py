"""Database initialisation and seeding (Phase 2)."""

from __future__ import annotations

import logging

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.core.constants import AMBULANCE_FLEET, HOSPITALS, ZONE_BY_ID
from backend.database.base import Base
from backend.database.models import Ambulance, Hospital
from backend.database.session import SessionLocal, engine

logger = logging.getLogger(__name__)


def init_db() -> None:
    """Create all tables (idempotent) and seed reference data if empty."""
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        _seed_hospitals(db)
        _seed_ambulances(db)
    logger.info("Database initialised (tables present, reference data seeded)")


def _seed_hospitals(db: Session) -> None:
    if db.scalar(select(func.count(Hospital.id))) == 0:
        for h in HOSPITALS:
            row = {k: v for k, v in h.items() if k not in ("lat", "lng")}
            row["latitude"] = h["lat"]
            row["longitude"] = h["lng"]
            db.add(Hospital(**row))
        db.commit()
        logger.info("Seeded %d hospitals", len(HOSPITALS))


def _seed_ambulances(db: Session) -> None:
    if db.scalar(select(func.count(Ambulance.code))) == 0:
        for a in AMBULANCE_FLEET:
            zone = ZONE_BY_ID[a["zone_id"]]
            db.add(Ambulance(code=a["code"], zone_id=a["zone_id"],
                             status="AVAILABLE", availability=1,
                             latitude=zone["lat"], longitude=zone["lng"]))
        db.commit()
        logger.info("Seeded %d ambulances", len(AMBULANCE_FLEET))
