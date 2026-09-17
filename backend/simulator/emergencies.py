"""Emergency-request simulator — demand driven by time of day, weather,
traffic conditions and active incidents.

    demand = base_rate x rush_factor x (1 + 1.5*rain_norm + 0.6*congestion)
    major accident -> immediate trauma emergencies (correlation)
"""

from __future__ import annotations

import random
from datetime import timedelta

from backend.core.constants import ZONE_BY_ID
from backend.simulator import incidents
from backend.simulator.state import ActiveEmergency, ActiveIncident, SimulationState

_BASE_RATE = 0.028  # requests per minute per zone (calm conditions)


def _tod_factor(hour: float) -> float:
    if 8 <= hour < 11:
        return 1.55
    if 17 <= hour < 21:
        return 1.40
    if 23 <= hour or hour < 5:
        return 0.45
    return 1.0


def _severity(rng: random.Random, stress: float) -> str:
    # stress in [0, 1] shifts the distribution toward HIGH/CRITICAL
    weights = [max(0.05, 0.45 - 0.25 * stress), 0.35,
               0.12 + 0.15 * stress, 0.08 + 0.10 * stress]
    return rng.choices(("LOW", "MEDIUM", "HIGH", "CRITICAL"), weights=weights)[0]


def spawn(state: SimulationState, zone_id: str, event_type: str,
          severity: str, n: int = 1) -> list[ActiveEmergency]:
    """Spawn n emergencies in a zone (used by ticks AND scenarios)."""
    meta = ZONE_BY_ID[zone_id]
    created = []
    for _ in range(n):
        em = ActiveEmergency(
            id=state.next_emergency_id(), zone_id=zone_id, event_type=event_type,
            severity=severity, created_at=state.now,
            lat=meta["lat"] + state.rng.uniform(-0.008, 0.008),
            lng=meta["lng"] + state.rng.uniform(-0.008, 0.008),
        )
        state.emergencies.append(em)
        state.emergency_log.append((state.now, zone_id))
        created.append(em)
    return created


def update(state: SimulationState, dt_min: float) -> None:
    for zone_id, zs in state.zones.items():
        rain_norm = min(zs.weather["rainfall"] / 20.0, 1.0)
        hour = state.now.hour + state.now.minute / 60.0
        stress = max(rain_norm, zs.traffic["congestion"])
        rate = (_BASE_RATE * _tod_factor(hour)
                * (1 + 1.5 * rain_norm + 0.6 * zs.traffic["congestion"])
                + (0.010 if state.active_incidents(zone_id) else 0.0)) * dt_min
        if state.rng.random() < rate:
            r = state.rng.random()
            etype = "MEDICAL" if r < 0.60 else "CRIME" if r < 0.78 else \
                "FIRE" if r < 0.85 else "TRAUMA"
            spawn(state, zone_id, etype, _severity(state.rng, stress))


def _on_major_accident(state: SimulationState, inc: ActiveIncident) -> None:
    """A major accident produces 1-2 immediate trauma emergencies."""
    n = state.rng.randint(1, 2)
    sev = "CRITICAL" if inc.severity == "CRITICAL" else "HIGH"
    spawn(state, inc.zone_id, "TRAUMA", sev, n=n)


# wire the incident-module hook (correlation: accident -> ambulance demand)
incidents.on_major_accident = _on_major_accident
