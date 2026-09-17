"""SQLAlchemy ORM models — Phase 2.

Eight spec tables plus one extension (hospital_status_log, ADR-008) that
provides the occupancy history required by the hospital-load model and
analytics. All models follow SQLAlchemy 2.0 typed style and work identically
on SQLite and PostgreSQL.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Float, Index, Integer, String, JSON
from sqlalchemy.orm import Mapped, mapped_column

from backend.database.base import Base


def utcnow() -> datetime:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc)


class TrafficData(Base):
    __tablename__ = "traffic_data"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    zone_id: Mapped[str] = mapped_column(String(8), nullable=False)
    vehicle_count: Mapped[int] = mapped_column(Integer, nullable=False)
    average_speed: Mapped[float] = mapped_column(Float, nullable=False)
    congestion_level: Mapped[float] = mapped_column(Float, nullable=False)

    __table_args__ = (Index("ix_traffic_zone_ts", "zone_id", "timestamp"),)


class WeatherData(Base):
    __tablename__ = "weather_data"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    zone_id: Mapped[str] = mapped_column(String(8), nullable=False)
    temperature: Mapped[float] = mapped_column(Float, nullable=False)
    rainfall: Mapped[float] = mapped_column(Float, nullable=False)
    humidity: Mapped[float] = mapped_column(Float, nullable=False)
    wind_speed: Mapped[float] = mapped_column(Float, nullable=False)
    weather_condition: Mapped[str] = mapped_column(String(16), nullable=False)

    __table_args__ = (Index("ix_weather_zone_ts", "zone_id", "timestamp"),)


class EmergencyEvent(Base):
    __tablename__ = "emergency_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    zone_id: Mapped[str] = mapped_column(String(8), nullable=False)
    event_type: Mapped[str] = mapped_column(String(16), nullable=False)
    severity: Mapped[str] = mapped_column(String(8), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=True)
    longitude: Mapped[float] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="OPEN", nullable=False)

    __table_args__ = (Index("ix_emergency_zone_ts", "zone_id", "timestamp"),)


class RoadIncident(Base):
    __tablename__ = "road_incidents"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    zone_id: Mapped[str] = mapped_column(String(8), nullable=False)
    incident_type: Mapped[str] = mapped_column(String(24), nullable=False)
    severity: Mapped[str] = mapped_column(String(8), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="ACTIVE", nullable=False)

    __table_args__ = (Index("ix_incident_zone_ts", "zone_id", "timestamp"),)


class Hospital(Base):
    """Current-state table (one row per facility)."""
    __tablename__ = "hospitals"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    zone_id: Mapped[str] = mapped_column(String(8), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=True)
    longitude: Mapped[float] = mapped_column(Float, nullable=True)
    total_beds: Mapped[int] = mapped_column(Integer, nullable=False)
    occupied_beds: Mapped[int] = mapped_column(Integer, nullable=False)
    emergency_capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    emergency_occupancy: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class HospitalStatusLog(Base):
    """Extension table (ADR-008): occupancy history for ML + analytics."""
    __tablename__ = "hospital_status_log"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    hospital_id: Mapped[int] = mapped_column(Integer, nullable=False)
    occupied_beds: Mapped[int] = mapped_column(Integer, nullable=False)
    emergency_occupancy: Mapped[int] = mapped_column(Integer, nullable=False)
    total_beds: Mapped[int] = mapped_column(Integer, nullable=False)
    emergency_capacity: Mapped[int] = mapped_column(Integer, nullable=False)

    __table_args__ = (Index("ix_hosplog_hosp_ts", "hospital_id", "timestamp"),)


class Ambulance(Base):
    """Current-state table (one row per vehicle)."""
    __tablename__ = "ambulances"
    code: Mapped[str] = mapped_column(String(16), primary_key=True)
    zone_id: Mapped[str] = mapped_column(String(8), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="AVAILABLE", nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=True)
    longitude: Mapped[float] = mapped_column(Float, nullable=True)
    availability: Mapped[int] = mapped_column(Integer, default=1, nullable=False)


class Prediction(Base):
    __tablename__ = "predictions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    zone_id: Mapped[str] = mapped_column(String(8), nullable=False)
    risk_type: Mapped[str] = mapped_column(String(24), nullable=False)
    probability: Mapped[float] = mapped_column(Float, nullable=True)
    value: Mapped[float] = mapped_column(Float, nullable=True)
    prediction_horizon: Mapped[int] = mapped_column(Integer, nullable=False)
    model_version: Mapped[str] = mapped_column(String(40), default="baseline", nullable=False)
    top_factors: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    __table_args__ = (Index("ix_prediction_zone_ts", "zone_id", "timestamp"),)


class Recommendation(Base):
    __tablename__ = "recommendations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    zone_id: Mapped[str | None] = mapped_column(String(8), nullable=True)
    recommendation_type: Mapped[str] = mapped_column(String(32), nullable=False)
    priority: Mapped[str] = mapped_column(String(8), nullable=False)
    action: Mapped[str] = mapped_column(String(240), nullable=False)
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    expected_impact: Mapped[str | None] = mapped_column(String(240), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="PENDING", nullable=False)

    __table_args__ = (Index("ix_rec_ts", "timestamp"),)
