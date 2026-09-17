"""Hospital simulator — occupancy evolves with admissions from transported
emergencies plus slow mean-reverting drift (discharges).

    emergency demand ↑ -> transports ↑ -> hospital load ↑
"""

from __future__ import annotations

import random

from backend.simulator.state import SimulationState


def admit(state: SimulationState, hospital_id: int, emergency_patients: int = 1,
          bed_patients: int = 0) -> bool:
    """Admit patients; respects emergency capacity. Returns success."""
    h = next((x for x in state.hospitals if x.id == hospital_id), None)
    if h is None:
        return False
    if h.emergency_occupancy + emergency_patients > h.emergency_capacity:
        return False  # hospital at emergency capacity
    h.emergency_occupancy = min(h.emergency_capacity,
                                h.emergency_occupancy + emergency_patients)
    h.occupied_beds = min(h.total_beds, h.occupied_beds + bed_patients)
    return True


def update(state: SimulationState, dt_min: float) -> None:
    for h in state.hospitals:
        # Emergency ward: admissions arrive via ambulance transports (event-driven);
        # discharges scale with how far occupancy is above its baseline, so load
        # genuinely rises during demand waves and decays afterwards.
        base = h.baseline_emergency_occupancy
        excess = h.emergency_occupancy - base
        if excess > 0:
            if state.rng.random() < min(0.9, excess * 0.02 * dt_min):
                h.emergency_occupancy -= 1
        elif excess < 0:
            if state.rng.random() < min(0.05, -excess * 0.01 * dt_min):
                h.emergency_occupancy += 1  # walk-ins refill toward baseline

        # Ward beds: slow drift toward a busy-day level + rain effect.
        rain_norm = min(state.zones[h.zone_id].weather["rainfall"] / 20.0, 1.0)
        target = int(h.total_beds * (0.62 + 0.06 * rain_norm))
        h.occupied_beds += int(round((target - h.occupied_beds) * 0.004 * dt_min))
        h.occupied_beds = max(0, min(h.total_beds, h.occupied_beds))
