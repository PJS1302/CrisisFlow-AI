"""Simulation clock + shared mutable simulation state (Phase 3).

The state is a plain in-memory object mutated by each simulator module every
tick. It is the single source of truth for the live dashboard; historical rows
are persisted through the ingestion pipeline (Phase 4).
"""

from __future__ import annotations

import random
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from backend.core.constants import AMBULANCE_FLEET, HOSPITALS, ZONES


@dataclass
class ActiveIncident:
    id: int
    zone_id: str
    incident_type: str
    severity: str
    blockage: float
    started_at: datetime
    ends_at: datetime
    lat: float
    lng: float
    status: str = "ACTIVE"


@dataclass
class ActiveEmergency:
    id: int
    zone_id: str
    event_type: str
    severity: str
    created_at: datetime
    lat: float
    lng: float
    status: str = "OPEN"          # OPEN -> DISPATCHED -> ... -> CLOSED
    assigned_ambulance: str | None = None
    hospital_id: int | None = None
    response_minutes: float | None = None


@dataclass
class ZoneState:
    zone_id: str
    weather: dict = field(default_factory=dict)
    traffic: dict = field(default_factory=dict)


@dataclass
class HospitalState:
    id: int
    name: str
    zone_id: str
    lat: float
    lng: float
    total_beds: int
    occupied_beds: int
    emergency_capacity: int
    emergency_occupancy: int
    baseline_emergency_occupancy: int = 0


@dataclass
class AmbulanceState:
    code: str
    home_zone: str
    status: str = "AVAILABLE"     # AVAILABLE/EN_ROUTE/AT_SCENE/TRANSPORTING/AT_HOSPITAL/RETURNING
    lat: float = 0.0
    lng: float = 0.0
    job: ActiveEmergency | None = None
    hospital: int | None = None
    timer_min: float = 0.0


class SimulationState:
    """Everything the simulators, engines and API need about the world."""

    def __init__(self, seed: int = 42,
                 start: datetime | None = None) -> None:
        self.rng = random.Random(seed)
        # The simulation clock starts at the real current time (tests may pin it).
        self.now = start or datetime.now(timezone.utc).replace(microsecond=0)
        self.cycle = 0

        self.zones: dict[str, ZoneState] = {}
        for z in ZONES:
            zs = ZoneState(zone_id=z["zone_id"])
            zs.weather = {"condition": "CLEAR", "rainfall": 0.0, "humidity": 60.0,
                          "temperature": 27.0, "wind_speed": 9.0}
            zs.traffic = {"speed": z["base_speed"], "volume": z["base_volume"],
                          "congestion": 0.15, "free_flow": z["base_speed"],
                          "response_multiplier": 1.0}
            self.zones[zs.zone_id] = zs

        self.hospitals = [HospitalState(**h) for h in HOSPITALS]
        for h in self.hospitals:
            h.baseline_emergency_occupancy = h.emergency_occupancy
        self.ambulances = []
        for a in AMBULANCE_FLEET:
            z = next(z for z in ZONES if z["zone_id"] == a["zone_id"])
            self.ambulances.append(AmbulanceState(code=a["code"], home_zone=a["zone_id"],
                                                  lat=z["lat"], lng=z["lng"]))

        self.incidents: list[ActiveIncident] = []
        self.emergencies: list[ActiveEmergency] = []
        self.emergency_log: deque[tuple[datetime, str]] = deque(maxlen=20000)

        self._incident_seq = 0
        self._emergency_seq = 0
        self.weather_override: dict | None = None  # set by scenarios

    # -- id generators (ms timestamp + seq -> collision-free across restarts)
    def next_incident_id(self) -> int:
        self._incident_seq += 1
        return int(self.now.timestamp() * 1000) % 10**12 + self._incident_seq

    def next_emergency_id(self) -> int:
        self._emergency_seq += 1
        return int(self.now.timestamp() * 1000) % 10**12 + self._emergency_seq

    def advance(self, minutes: float) -> None:
        self.now = self.now + timedelta(minutes=minutes)
        self.cycle += 1

    # -- convenience accessors ------------------------------------------
    def active_incidents(self, zone_id: str | None = None) -> list[ActiveIncident]:
        return [i for i in self.incidents
                if i.status == "ACTIVE" and (zone_id is None or i.zone_id == zone_id)]

    def open_emergencies(self) -> list[ActiveEmergency]:
        return [e for e in self.emergencies if e.status in ("OPEN", "DISPATCHED")]

    def available_ambulances(self) -> list[AmbulanceState]:
        return [a for a in self.ambulances if a.status == "AVAILABLE"]

    def requests_last_minutes(self, minutes: int, zone_id: str | None = None) -> int:
        cutoff = self.now - timedelta(minutes=minutes)
        return sum(1 for ts, z in self.emergency_log
                   if ts >= cutoff and (zone_id is None or z == zone_id))
