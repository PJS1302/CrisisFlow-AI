"""Anomaly detection (Phase 9).

Two layers:
1. Explainable statistical rule: observed vs per-zone/hour historical baseline
   (mean + max(3*sigma, floor)). The reason string carries the numbers.
2. Isolation Forest over standardised deviation features for a combined
   anomaly score (trained in scripts/train_models.py, loaded via registry).
"""

from __future__ import annotations

import joblib
import numpy as np

DEMAND_FLOOR = 8.0  # spec example: 8-12 expected -> 27 observed = anomaly


class AnomalyDetector:
    """detect() -> list of anomalies with observed/expected/score."""

    def __init__(self, baselines: dict, model_path: str | None = None) -> None:
        self.baselines = baselines.get("demand", {}), baselines.get("speed", {}), baselines
        self.demand_base = baselines.get("demand", {})
        self.speed_base = baselines.get("speed", {})
        self.iforest: object | None = None
        if model_path:
            try:
                self.iforest = joblib.load(model_path)
            except Exception:
                self.iforest = None

    # -- statistical layer ------------------------------------------------
    def _demand_anomaly(self, zone_id: str, hour: int, observed_30m: int) -> dict | None:
        base = self.demand_base.get(zone_id, {}).get(
            hour, {"mean": 5.0, "std": 2.0})
        expected = max(base["mean"], 1.0)
        threshold = expected + max(3 * max(base["std"], 0.5), DEMAND_FLOOR / 2)
        if observed_30m > max(threshold, DEMAND_FLOOR):
            z = (observed_30m - expected) / max(base["std"], 0.5)
            return {"zone_id": zone_id, "type": "EMERGENCY_SPIKE",
                    "observed": observed_30m, "expected": round(expected, 1),
                    "score": round(min(1.0, z / 6), 2),
                    "reason": (f"{observed_30m} requests in 30 min vs expected "
                               f"~{expected:.0f} (zone/hour baseline)")}
        return None

    def _speed_anomaly(self, zone_id: str, hour: int, speed: float,
                       congestion: float) -> dict | None:
        base = self.speed_base.get(zone_id, {}).get(hour)
        if base and speed < 0.65 * base and congestion > 0.5:
            return {"zone_id": zone_id, "type": "TRAFFIC_DROP",
                    "observed": round(speed, 1), "expected": round(base, 1),
                    "score": round(min(1.0, (base - speed) / base * 1.5), 2),
                    "reason": (f"avg speed {speed:.0f} km/h vs typical "
                               f"{base:.0f} km/h for this hour")}
        return None

    def _occupancy_anomaly(self, hospital_id: int, ratio: float) -> dict | None:
        occ = self.baselines[2].get("occupancy", {})
        base = occ.get(hospital_id, 0.6)
        if ratio > max(base + 0.18, 0.9):
            return {"zone_id": None, "hospital_id": hospital_id,
                    "type": "HOSPITAL_OVERLOAD", "observed": round(ratio, 2),
                    "expected": round(base, 2), "score": round(min(1.0, ratio), 2),
                    "reason": (f"emergency load at {ratio:.0%} vs usual {base:.0%}")}
        return None

    # -- public API --------------------------------------------------------
    def detect(self, hour: int, zones: list[dict],
               hospitals: list[dict]) -> list[dict]:
        anomalies = []
        for z in zones:
            hit = self._demand_anomaly(z["zone_id"], hour, z["requests_30m"])
            if hit:
                anomalies.append(hit)
            hit = self._speed_anomaly(z["zone_id"], hour, z["speed"], z["congestion"])
            if hit:
                anomalies.append(hit)
        for h in hospitals:
            hit = self._occupancy_anomaly(h["hospital_id"], h["occupancy_ratio"])
            if hit:
                anomalies.append(hit)

        # Isolation Forest combined score (optional artifact)
        if self.iforest is not None and zones:
            X = np.array([[z["requests_30m"], z["congestion"],
                           h["occupancy_ratio"] if h else 0]
                          for z, h in zip(zones, hospitals + [None] * len(zones))][:len(zones)],
                         dtype=float)
            try:
                scores = -self.iforest.score_samples(X)
                for a, s in zip(anomalies, scores):
                    a["iforest_score"] = round(float(s), 3)
            except Exception:
                pass
        return anomalies
