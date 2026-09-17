"""Road-incident simulator — Poisson spawns boosted by rain/congestion.

Major accidents immediately trigger trauma emergencies (the accident ->
ambulance-demand correlation) by registering them with the emergency module.
"""

from __future__ import annotations

import random

from backend.core.constants import ZONE_BY_ID
from backend.simulator.state import ActiveIncident, SimulationState

_TYPE_WEIGHTS_CLEAR = {"MINOR_ACCIDENT": 0.34, "MAJOR_ACCIDENT": 0.10,
                       "BREAKDOWN": 0.36, "ROAD_CLOSURE": 0.14, "FIRE": 0.06}
_TYPE_WEIGHTS_RAIN = {"MINOR_ACCIDENT": 0.38, "MAJOR_ACCIDENT": 0.22,
                      "BREAKDOWN": 0.20, "ROAD_CLOSURE": 0.12, "FIRE": 0.08}
_BLOCKAGE = {"LOW": 0.10, "MEDIUM": 0.22, "HIGH": 0.38, "CRITICAL": 0.52}
_DURATION = {"MINOR_ACCIDENT": (15, 35), "MAJOR_ACCIDENT": (40, 80),
             "BREAKDOWN": (20, 50), "ROAD_CLOSURE": (45, 90), "FIRE": (35, 70)}
_SEVERITY = {"MINOR_ACCIDENT": ("LOW", "MEDIUM"), "MAJOR_ACCIDENT": ("HIGH", "CRITICAL"),
             "BREAKDOWN": ("LOW", "MEDIUM"), "ROAD_CLOSURE": ("MEDIUM", "HIGH"),
             "FIRE": ("HIGH", "CRITICAL")}

on_major_accident = None  # hook set by emergency module (avoids import cycle)


def _weighted_pick(rng: random.Random, table: dict[str, float]) -> str:
    r = rng.random()
    acc = 0.0
    for k, p in table.items():
        acc += p
        if r <= acc:
            return k
    return next(iter(table))


def update(state: SimulationState, dt_min: float) -> None:
    # 1) expire old incidents
    for inc in state.incidents:
        if inc.status == "ACTIVE" and state.now >= inc.ends_at:
            inc.status = "RESOLVED"

    # 2) spawn new ones
    for zone_id, zs in state.zones.items():
        rain_norm = min(zs.weather["rainfall"] / 20.0, 1.0)
        congestion = zs.traffic["congestion"]
        rate = 0.004 * (1 + 2.4 * rain_norm + 0.8 * congestion) * dt_min
        if state.rng.random() < rate:
            table = _TYPE_WEIGHTS_RAIN if rain_norm > 0.3 else _TYPE_WEIGHTS_CLEAR
            itype = _weighted_pick(state.rng, table)
            severity = state.rng.choices(_SEVERITY[itype], weights=[0.6, 0.4])[0]
            meta = ZONE_BY_ID[zone_id]
            lo, hi = _DURATION[itype]
            inc = ActiveIncident(
                id=state.next_incident_id(), zone_id=zone_id, incident_type=itype,
                severity=severity, blockage=_BLOCKAGE[severity],
                started_at=state.now,
                ends_at=state.now.replace(microsecond=0) + __import__("datetime").timedelta(
                    minutes=state.rng.uniform(lo, hi)),
                lat=meta["lat"] + state.rng.uniform(-0.008, 0.008),
                lng=meta["lng"] + state.rng.uniform(-0.008, 0.008),
            )
            state.incidents.append(inc)
            if itype == "MAJOR_ACCIDENT" and on_major_accident:
                on_major_accident(state, inc)
