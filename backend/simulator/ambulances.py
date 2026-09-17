"""Ambulance simulator — dispatch + lifecycle timers + movement.

Lifecycle: AVAILABLE -> EN_ROUTE -> AT_SCENE -> (TRANSPORTING -> AT_HOSPITAL)?
-> RETURNING -> AVAILABLE. Travel times scale with the zone's
response-time multiplier (traffic + weather conditions).
"""

from __future__ import annotations

import math
import random

from backend.simulator import hospitals as hospital_sim
from backend.simulator.state import ActiveEmergency, AmbulanceState, SimulationState


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def travel_minutes(state: SimulationState, lat1: float, lng1: float,
                   lat2: float, lng2: float) -> float:
    # City-average response-time multiplier (traffic congestion + weather).
    mults = [z.traffic["response_multiplier"] for z in state.zones.values()]
    mult = sum(mults) / len(mults)
    km = haversine_km(lat1, lng1, lat2, lng2)
    return max(2.0, km / 38.0 * 60.0 * mult)  # 38 km/h effective city speed


def _nearest_available(state: SimulationState, em: ActiveEmergency) -> AmbulanceState | None:
    best, best_d = None, float("inf")
    for amb in state.available_ambulances():
        d = haversine_km(amb.lat, amb.lng, em.lat, em.lng)
        if d < best_d:
            best, best_d = amb, d
    return best


def _move_toward(amb: AmbulanceState, lat: float, lng: float, frac: float) -> None:
    amb.lat += (lat - amb.lat) * frac
    amb.lng += (lng - amb.lng) * frac


def dispatch(state: SimulationState, em: ActiveEmergency) -> AmbulanceState | None:
    """Greedy nearest-available dispatch (history generation + fallback).

    The OR-Tools allocator (Phase 11) replaces this in the live cycle.
    """
    amb = _nearest_available(state, em)
    if amb is None:
        return None
    eta = travel_minutes(state, amb.lat, amb.lng, em.lat, em.lng)
    amb.status = "EN_ROUTE"
    amb.job = em
    amb.timer_min = eta
    em.status = "DISPATCHED"
    em.assigned_ambulance = amb.code
    return amb


def update(state: SimulationState, dt_min: float) -> None:
    for amb in state.ambulances:
        if amb.status == "AVAILABLE":
            continue
        amb.timer_min -= dt_min

        if amb.status == "EN_ROUTE" and amb.job:
            _move_toward(amb, amb.job.lat, amb.job.lng, min(1.0, dt_min / 8.0))
            if amb.timer_min <= 0:
                amb.job.response_minutes = (
                    state.now - amb.job.created_at).total_seconds() / 60.0
                amb.status = "AT_SCENE"
                amb.job.status = "AT_SCENE"
                amb.timer_min = random.uniform(7, 12)  # on-scene stabilisation

        elif amb.status == "AT_SCENE" and amb.job:
            if amb.timer_min <= 0:
                needs_transport = (amb.job.severity in ("HIGH", "CRITICAL")
                                   or amb.job.event_type in ("TRAUMA", "MEDICAL"))
                if needs_transport:
                    # choose nearest hospital with emergency capacity
                    cands = [h for h in state.hospitals
                             if h.emergency_occupancy < h.emergency_capacity]
                    if cands:
                        h = min(cands, key=lambda x: haversine_km(
                            amb.lat, amb.lng, x.lat, x.lng))
                        amb.hospital = h.id
                        amb.status = "TRANSPORTING"
                        amb.timer_min = travel_minutes(
                            state, amb.lat, amb.lng, h.lat, h.lng)
                        amb.job.status = "TRANSPORTING"
                        continue
                _release(state, amb, transport=False)

        elif amb.status == "TRANSPORTING" and amb.job:
            h = next((x for x in state.hospitals if x.id == amb.hospital), None)
            if h:
                _move_toward(amb, h.lat, h.lng, min(1.0, dt_min / 8.0))
            if amb.timer_min <= 0:
                if h:
                    hospital_sim.admit(state, h.id, emergency_patients=1,
                                       bed_patients=1 if amb.job.severity == "CRITICAL" else 0)
                amb.status = "AT_HOSPITAL"
                amb.timer_min = 5.0  # handover

        elif amb.status == "AT_HOSPITAL":
            if amb.timer_min <= 0:
                _release(state, amb, transport=True)

        elif amb.status == "RETURNING":
            _move_toward(amb, _zone_lat(amb.home_zone), _zone_lng(amb.home_zone),
                         min(1.0, dt_min / 8.0))
            if amb.timer_min <= 0:
                amb.status = "AVAILABLE"
                amb.lat, amb.lng = _zone_lat(amb.home_zone), _zone_lng(amb.home_zone)


def _release(state: SimulationState, amb: AmbulanceState, transport: bool) -> None:
    if amb.job:
        amb.job.status = "CLOSED"
        amb.job = None
    amb.hospital = None
    amb.status = "RETURNING"
    home = amb.home_zone
    amb.timer_min = travel_minutes(state, amb.lat, amb.lng,
                                   _zone_lat(home), _zone_lng(home))


def _zone_lat(zone_id: str) -> float:
    from backend.core.constants import ZONE_BY_ID
    return ZONE_BY_ID[zone_id]["lat"]


def _zone_lng(zone_id: str) -> float:
    from backend.core.constants import ZONE_BY_ID
    return ZONE_BY_ID[zone_id]["lng"]
