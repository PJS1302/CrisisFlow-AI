"""Scenario engine — inject correlated crises into the running simulation.

This powers the demo story: "at 10:30 I introduced an accident and heavy
rainfall, and the system detected, predicted, optimised and recommended."
"""

from __future__ import annotations

from datetime import timedelta

from backend.simulator import emergencies
from backend.simulator.state import SimulationState

SCENARIO_NAMES = ("HEAVY_RAINFALL", "MAJOR_ACCIDENT", "MULTI_CRISIS", "ROAD_CLOSURE")


def apply(state: SimulationState, name: str, zone_id: str | None = None) -> dict:
    zone_id = zone_id or "B"
    if name == "HEAVY_RAINFALL":
        state.weather_override = {
            "condition": "HEAVY_RAIN", "rainfall": 16.0,
            "until": state.now + timedelta(minutes=45)}
        return {"scenario": name, "zones_affected": list(state.zones),
                "duration_minutes": 45}

    if name == "MAJOR_ACCIDENT":
        incs = state.active_incidents(zone_id)
        # Force-spawn a severe accident via the incident module's hook path.
        from backend.simulator import incidents as inc_mod
        from backend.core.constants import ZONE_BY_ID
        meta = ZONE_BY_ID[zone_id]
        from backend.simulator.state import ActiveIncident
        inc = ActiveIncident(
            id=state.next_incident_id(), zone_id=zone_id,
            incident_type="MAJOR_ACCIDENT", severity="CRITICAL", blockage=0.52,
            started_at=state.now, ends_at=state.now + timedelta(minutes=60),
            lat=meta["lat"], lng=meta["lng"])
        state.incidents.append(inc)
        inc_mod.on_major_accident(state, inc)
        _ = incs
        return {"scenario": name, "zone": zone_id, "incident": inc.id,
                "trauma_emergencies_spawned": True}

    if name == "MULTI_CRISIS":
        apply(state, "HEAVY_RAINFALL")
        apply(state, "MAJOR_ACCIDENT", zone_id)
        apply(state, "MAJOR_ACCIDENT", "D" if zone_id != "D" else "C")
        emergencies.spawn(state, zone_id, "MEDICAL", "CRITICAL", n=3)
        return {"scenario": name, "zones_affected": list(state.zones)}

    if name == "ROAD_CLOSURE":
        from backend.simulator.state import ActiveIncident
        from backend.core.constants import ZONE_BY_ID
        meta = ZONE_BY_ID[zone_id]
        inc = ActiveIncident(
            id=state.next_incident_id(), zone_id=zone_id,
            incident_type="ROAD_CLOSURE", severity="HIGH", blockage=0.38,
            started_at=state.now, ends_at=state.now + timedelta(minutes=90),
            lat=meta["lat"], lng=meta["lng"])
        state.incidents.append(inc)
        return {"scenario": name, "zone": zone_id, "incident": inc.id}

    raise ValueError(f"Unknown scenario: {name}. Choose from {SCENARIO_NAMES}")
