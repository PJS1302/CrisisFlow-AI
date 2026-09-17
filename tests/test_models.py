"""Phase 2 gate: ORM models create, insert, query, and enforce constraints."""

from datetime import datetime, timezone

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database.models import (Ambulance, EmergencyEvent, Hospital,
                                     HospitalStatusLog, Prediction,
                                     Recommendation, RoadIncident, TrafficData,
                                     WeatherData)
from backend.database.session import engine


@pytest.fixture()
def db() -> Session:
    from backend.database.base import Base
    Base.metadata.create_all(bind=engine)
    with Session(engine) as s:
        for table in reversed(Base.metadata.sorted_tables):
            s.execute(table.delete())
        s.commit()
        yield s
        s.rollback()


def _ts():
    return datetime(2026, 9, 14, 10, 30, tzinfo=timezone.utc)


def test_all_tables_create_and_roundtrip(db: Session) -> None:
    db.add(TrafficData(timestamp=_ts(), zone_id="A", vehicle_count=500,
                       average_speed=38.5, congestion_level=0.42))
    db.add(WeatherData(timestamp=_ts(), zone_id="A", temperature=27.1,
                       rainfall=9.5, humidity=84, wind_speed=12.0,
                       weather_condition="HEAVY_RAIN"))
    db.add(EmergencyEvent(timestamp=_ts(), zone_id="B", event_type="TRAUMA",
                          severity="HIGH", latitude=11.0, longitude=76.95,
                          status="OPEN"))
    db.add(RoadIncident(timestamp=_ts(), zone_id="B",
                        incident_type="MAJOR_ACCIDENT", severity="CRITICAL"))
    db.add(HospitalStatusLog(timestamp=_ts(), hospital_id=1, occupied_beds=520,
                             emergency_occupancy=30, total_beds=800,
                             emergency_capacity=60))
    db.add(Prediction(timestamp=_ts(), zone_id="B", risk_type="CONGESTION",
                      probability=0.91, prediction_horizon=30))
    db.add(Recommendation(timestamp=_ts(), zone_id="B",
                          recommendation_type="DEPLOY_AMBULANCE", priority="HIGH",
                          action="Deploy AMB-03 → Zone B", reason="test",
                          expected_impact="faster response"))
    db.commit()

    assert db.scalar(select(func_count(TrafficData))) == 1
    assert db.scalar(select(func_count(EmergencyEvent))) == 1
    assert db.scalar(select(func_count(Prediction))) == 1
    got = db.scalar(select(Recommendation))
    assert got.action == "Deploy AMB-03 → Zone B"
    assert got.status == "PENDING"


def func_count(model):
    from sqlalchemy import func
    return func.count(model.id)


def test_hospital_unique_name(db: Session) -> None:
    db.add(Hospital(id=1, name="Test Hospital", zone_id="A", total_beds=100,
                    occupied_beds=50, emergency_capacity=20,
                    emergency_occupancy=5))
    db.commit()
    db.add(Hospital(id=2, name="Test Hospital", zone_id="B", total_beds=100,
                    occupied_beds=50, emergency_capacity=20,
                    emergency_occupancy=5))
    with pytest.raises(Exception):
        db.commit()
    db.rollback()


def test_ambulance_pk_is_code(db: Session) -> None:
    db.add(Ambulance(code="AMB-99", zone_id="A", status="AVAILABLE",
                     latitude=11.0, longitude=76.9, availability=1))
    db.commit()
    got = db.get(Ambulance, "AMB-99")
    assert got.zone_id == "A"
