"""Collectors — convert in-memory simulation state into DB-row dicts.

Every tick these rows flow through the ingestion pipeline (validate -> clean
-> persist). Only *new* events per tick are emitted to keep writes small.
"""

from __future__ import annotations

from backend.simulator.state import SimulationState


def traffic_rows(state: SimulationState) -> list[dict]:
    return [{"timestamp": state.now, "zone_id": zid,
             "vehicle_count": zs.traffic["volume"],
             "average_speed": round(zs.traffic["speed"], 2),
             "congestion_level": zs.traffic["congestion"]}
            for zid, zs in state.zones.items()]


def weather_rows(state: SimulationState) -> list[dict]:
    return [{"timestamp": state.now, "zone_id": zid,
             "temperature": round(zs.weather["temperature"], 2),
             "rainfall": round(zs.weather["rainfall"], 2),
             "humidity": round(zs.weather["humidity"], 1),
             "wind_speed": round(zs.weather["wind_speed"], 1),
             "weather_condition": zs.weather["condition"]}
            for zid, zs in state.zones.items()]


def emergency_rows(state: SimulationState) -> list[dict]:
    """Emergencies created since the last collection (tracked by id set)."""
    seen = getattr(state, "_collected_emergency_ids", set())
    rows = []
    for em in state.emergencies:
        if em.id not in seen:
            seen.add(em.id)
            rows.append({"external_id": em.id, "timestamp": em.created_at,
                         "zone_id": em.zone_id, "event_type": em.event_type,
                         "severity": em.severity, "latitude": em.lat,
                         "longitude": em.lng, "status": em.status})
    state._collected_emergency_ids = seen  # noqa: SLF001 - intentional state extension
    return rows


def incident_rows(state: SimulationState) -> list[dict]:
    seen = getattr(state, "_collected_incident_ids", set())
    rows = []
    for inc in state.incidents:
        if inc.id not in seen:
            seen.add(inc.id)
            rows.append({"external_id": inc.id, "timestamp": inc.started_at,
                         "zone_id": inc.zone_id, "incident_type": inc.incident_type,
                         "severity": inc.severity, "status": inc.status})
    state._collected_incident_ids = seen  # noqa: SLF001
    return rows


def hospital_rows(state: SimulationState) -> list[dict]:
    return [{"timestamp": state.now, "hospital_id": h.id,
             "occupied_beds": h.occupied_beds,
             "emergency_occupancy": h.emergency_occupancy,
             "total_beds": h.total_beds,
             "emergency_capacity": h.emergency_capacity}
            for h in state.hospitals]
