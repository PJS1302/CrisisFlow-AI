"""Risk engine (Phase 10) — transparent, configurable zone risk score.

overall = 100 * sum(weight_i * sub_risk_i), weights configurable via
risk_config.json at the repo root (hot-reloaded per call, defaults in
constants). Every sub-risk and its contribution is returned — the score is
inspectable, not a black box. NOT a validated scientific/medical measure.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from backend.core.constants import (DEFAULT_RISK_WEIGHTS, SEVERITY_WEIGHTS,
                                    risk_level)

_CONFIG_PATH = Path(__file__).resolve().parents[2] / "risk_config.json"


def load_weights() -> dict[str, float]:
    if _CONFIG_PATH.exists():
        try:
            user = json.loads(_CONFIG_PATH.read_text())
            merged = dict(DEFAULT_RISK_WEIGHTS)
            merged.update({k: float(v) for k, v in user.items()})
            return merged
        except Exception:
            pass
    return dict(DEFAULT_RISK_WEIGHTS)


def clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def traffic_risk(congestion: float, speed: float, base_speed_hour: float) -> float:
    speed_drop = clamp01(1 - (speed / base_speed_hour)) if base_speed_hour > 0 else 0
    return round(clamp01(0.6 * congestion + 0.4 * speed_drop), 3)


def weather_risk(rainfall: float, condition: str) -> float:
    rain = clamp01(rainfall / 20.0)
    condition_risk = {"CLEAR": 0.0, "CLOUDY": 0.05, "FOG": 0.45,
                      "RAIN": 0.40, "HEAVY_RAIN": 0.75, "STORM": 0.95}
    return round(clamp01(0.6 * rain + 0.4 * condition_risk.get(condition, 0.2)), 3)


def emergency_risk(requests_30m: int, predicted_30m: float, expected: float) -> float:
    current = clamp01(requests_30m / max(expected * 2.5, 6))
    predicted = clamp01(predicted_30m / max(expected * 2.5, 6))
    return round(clamp01(0.5 * current + 0.5 * predicted), 3)


def hospital_risk(occupancy_ratio: float, predicted_ratio: float) -> float:
    return round(clamp01(max(occupancy_ratio, predicted_ratio) ** 1.2), 3)


def incident_risk(active_incidents: list[dict]) -> float:
    if not active_incidents:
        return 0.0
    total = sum(SEVERITY_WEIGHTS.get(i["severity"], 1.0) * i["blockage"]
                for i in active_incidents)
    return round(clamp01(total / 1.6), 3)


def compute_zone_risk(zone: dict, baselines_speed: float,
                      expected_demand: float, weights: dict[str, float] | None = None,
                      ) -> dict[str, Any]:
    """zone dict keys (live snapshot): congestion, speed, rainfall, condition,
    requests_30m, predicted_demand_30m, occupancy_ratio, predicted_hospital_ratio,
    incidents (list of {severity, blockage})."""
    w = weights or load_weights()
    sub = {
        "traffic": traffic_risk(zone["congestion"], zone["speed"], baselines_speed),
        "weather": weather_risk(zone["rainfall"], zone["condition"]),
        "emergency": emergency_risk(zone["requests_30m"],
                                    zone["predicted_demand_30m"], expected_demand),
        "hospital": hospital_risk(zone["occupancy_ratio"],
                                  zone["predicted_hospital_ratio"]),
        "incident": incident_risk(zone["incidents"]),
    }
    overall = 100 * sum(w[k] * v for k, v in sub.items())
    contributions = {k: round(100 * w[k] * v, 1) for k, v in sub.items()}
    score = round(overall, 1)
    return {
        "zone_id": zone["zone_id"],
        "sub_risks": sub,
        "weights": w,
        "contributions": contributions,
        "overall": score,
        "level": risk_level(score),
    }
