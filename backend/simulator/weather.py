"""Weather simulator — Markov-chain conditions with spatial coupling.

Rain influences every downstream simulator: traffic speed, incident rate,
emergency demand, response times. This is the root of the correlation tree.
"""

from __future__ import annotations

import math
import random

from backend.simulator.state import SimulationState

# rows: from -> {to: probability} (persistence-heavy by design)
TRANSITIONS: dict[str, dict[str, float]] = {
    "CLEAR":      {"CLEAR": 0.80, "CLOUDY": 0.17, "RAIN": 0.02, "FOG": 0.01},
    "CLOUDY":     {"CLOUDY": 0.62, "CLEAR": 0.20, "RAIN": 0.14, "FOG": 0.02, "HEAVY_RAIN": 0.02},
    "RAIN":       {"RAIN": 0.55, "CLOUDY": 0.20, "HEAVY_RAIN": 0.18, "CLEAR": 0.05, "STORM": 0.02},
    "HEAVY_RAIN": {"HEAVY_RAIN": 0.60, "RAIN": 0.25, "STORM": 0.10, "CLOUDY": 0.05},
    "STORM":      {"STORM": 0.45, "HEAVY_RAIN": 0.40, "RAIN": 0.15},
    "FOG":        {"FOG": 0.55, "CLEAR": 0.25, "CLOUDY": 0.20},
}

TYPICAL_RAINFALL = {"CLEAR": 0.0, "CLOUDY": 0.0, "RAIN": 4.0,
                    "HEAVY_RAIN": 13.0, "STORM": 22.0, "FOG": 0.0}

_ADJACENT = {"A": ["F", "B", "C"], "B": ["A", "E"], "C": ["A", "D"],
             "D": ["C", "E"], "E": ["B", "D"], "F": ["A"]}


def _pick(rng: random.Random, table: dict[str, float]) -> str:
    r = rng.random()
    acc = 0.0
    for state, p in table.items():
        acc += p
        if r <= acc:
            return state
    return next(iter(table))


def update(state: SimulationState, dt_min: float) -> None:
    """Advance weather in every zone by dt_min simulated minutes."""
    override = state.weather_override
    for zone_id, zs in state.zones.items():
        w = zs.weather

        if override and state.now < override["until"]:
            w["condition"] = override["condition"]
            w["rainfall"] = override["rainfall"] * (0.9 + 0.2 * state.rng.random())
        else:
            # Mostly-persistent own transition, 25% chance to follow a neighbour.
            if state.rng.random() < 0.25:
                nb = state.rng.choice(_ADJACENT[zone_id])
                w["condition"] = state.zones[nb].weather["condition"]
            else:
                w["condition"] = _pick(state.rng, TRANSITIONS[w["condition"]])
            target = TYPICAL_RAINFALL[w["condition"]]
            # Rainfall intensity drifts smoothly toward the condition's typical value.
            w["rainfall"] = max(0.0, w["rainfall"] + (target - w["rainfall"]) * 0.08
                                + state.rng.gauss(0, 0.4))

        rain = w["rainfall"]
        w["humidity"] = min(99.0, max(38.0, 55 + rain * 2.2 + (12 if w["condition"] == "FOG" else 0)
                                       + state.rng.gauss(0, 2)))
        hour = state.now.hour + state.now.minute / 60.0
        seasonal = 28.5 + 3.5 * math.sin((hour - 14) / 24 * 2 * math.pi)  # peak ~14:00
        w["temperature"] = seasonal - rain * 0.45 + state.rng.gauss(0, 0.4)
        w["wind_speed"] = max(2.0, 8 + (14 if w["condition"] == "STORM" else 0)
                              + rain * 0.5 + state.rng.gauss(0, 1.5))
