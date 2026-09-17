"""Traffic simulator — speed/volume/congestion driven by weather, incidents
and rush-hour profiles, with inertia (speed does not jump instantly).

Correlation chain implemented here:
    rainfall ↑ -> speed ↓ -> congestion ↑ -> response-time multiplier ↑
    incident blockage ↑ -> speed ↓ -> congestion ↑
"""

from __future__ import annotations

import random

from backend.core.constants import ZONE_BY_ID
from backend.simulator.state import SimulationState


def _tod_volume_factor(hour: float) -> float:
    if 8 <= hour < 11:
        return 1.35          # morning peak
    if 17 <= hour < 21:
        return 1.28          # evening peak
    if 23 <= hour or hour < 5:
        return 0.45          # night
    return 1.0


def _tod_speed_factor(hour: float) -> float:
    if 8 <= hour < 11:
        return 0.76
    if 17 <= hour < 21:
        return 0.80
    if 23 <= hour or hour < 5:
        return 1.08
    return 0.94


def update(state: SimulationState, dt_min: float) -> None:
    for zone_id, zs in state.zones.items():
        meta = ZONE_BY_ID[zone_id]
        w = zs.weather
        rain_norm = min(w["rainfall"] / 20.0, 1.0)
        fog = 0.25 if w["condition"] == "FOG" else 0.0
        blockage = min(sum(i.blockage for i in state.active_incidents(zone_id)), 0.55)

        hour = state.now.hour + state.now.minute / 60.0
        target_speed = (meta["base_speed"] * _tod_speed_factor(hour)
                        * (1 - 0.32 * rain_norm - fog - blockage))
        target_speed = max(6.0, target_speed)

        # Inertia: speed relaxes toward target with ~5 min time constant.
        cur = zs.traffic
        cur["speed"] = cur["speed"] + (target_speed - cur["speed"]) * min(1.0, dt_min / 5.0)

        volume_target = (meta["base_volume"] * _tod_volume_factor(hour)
                         * (1 - 0.15 * rain_norm))
        cur["volume"] = int(max(20, cur["volume"] + (volume_target - cur["volume"])
                                * min(1.0, dt_min / 6.0) + state.rng.gauss(0, 4)))

        # Congestion = fractional speed loss + volume pressure.
        speed_loss = 1 - (cur["speed"] / cur["free_flow"])
        volume_pressure = max(0.0, cur["volume"] / meta["base_volume"] - 1.0)
        cur["congestion"] = round(min(1.0, max(0.0, speed_loss + 0.25 * volume_pressure)), 4)
        cur["response_multiplier"] = round(1 + 0.9 * cur["congestion"] + 0.25 * rain_norm, 4)
