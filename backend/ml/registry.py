"""Model registry (inference) — loads trained artifacts, falls back to
transparent heuristics when artifacts are missing so the platform always runs
(training is a separate offline step; spec rule #13).
"""

from __future__ import annotations

import json
import logging
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np

from backend.ml.explain import top_factors
from backend.ml.features import (CONGESTION_FEATURES, DEMAND_FEATURES,
                                 HOSPITAL_FEATURES)

logger = logging.getLogger(__name__)

MODEL_DIR = Path(__file__).resolve().parents[2] / "models"


class ModelRegistry:
    def __init__(self, model_dir: Path = MODEL_DIR) -> None:
        self.dir = model_dir
        self.models: dict[str, object] = {}
        self.metrics: dict = {}
        self._load()

    def _load(self) -> None:
        for name in ("congestion", "demand", "hospital"):
            p = self.dir / f"{name}.joblib"
            if p.exists():
                try:
                    self.models[name] = joblib.load(p)
                    logger.info("Loaded model artifact: %s", p.name)
                except Exception as exc:
                    logger.warning("Could not load %s: %s", p, exc)
        mp = self.dir / "metrics.json"
        if mp.exists():
            try:
                self.metrics = json.loads(mp.read_text())
            except Exception:
                self.metrics = {}

    @property
    def trained(self) -> bool:
        return bool(self.models)

    # -- congestion -------------------------------------------------------
    def predict_congestion(self, feat: dict) -> dict:
        """feat: live feature dict matching CONGESTION_FEATURES."""
        if "congestion" in self.models:
            x = np.array([[float(feat[k]) for k in CONGESTION_FEATURES]])
            model = self.models["congestion"]
            proba = float(model.predict_proba(x)[0, 1])
            factors = top_factors(model, x, CONGESTION_FEATURES)
            version = self.metrics.get("congestion", {}).get("selected", "ml")
            return {"probability": round(proba, 4), "horizon_minutes": 30,
                    "top_factors": factors, "model_version": version}
        # heuristic fallback (documented): congestion + rain + blockage blend
        proba = min(1.0, 0.55 * feat["congestion_lag1"] * 1.4
                    + 0.25 * min(feat["rainfall"] / 15, 1)
                    + 0.20 * min(feat["incident_count_15m"] / 2, 1))
        factors = sorted([
            {"feature": "congestion_lag1", "contribution": feat["congestion_lag1"]},
            {"feature": "rainfall", "contribution": min(feat["rainfall"] / 15, 1)},
            {"feature": "incident_count_15m",
             "contribution": min(feat["incident_count_15m"] / 2, 1)},
        ], key=lambda d: -d["contribution"])
        return {"probability": round(proba, 4), "horizon_minutes": 30,
                "top_factors": factors, "model_version": "heuristic_fallback"}

    # -- emergency demand ---------------------------------------------------
    def predict_demand(self, feat: dict) -> dict:
        if "demand" in self.models:
            x = np.array([[float(feat[k]) for k in DEMAND_FEATURES]])
            model = self.models["demand"]
            value = float(max(0.0, model.predict(x)[0]))
            factors = top_factors(model, x, DEMAND_FEATURES)
            version = self.metrics.get("demand", {}).get("selected", "ml")
            return {"value": round(value, 2), "horizon_minutes": 30,
                    "top_factors": factors, "model_version": version}
        value = max(0.0, 0.6 * feat["count_lag1"] + 0.25 * feat["count_ma3"]
                    + 0.5 * min(feat["rainfall"] / 10, 1) + feat["incident_count"])
        return {"value": round(value, 2), "horizon_minutes": 30,
                "top_factors": [{"feature": "count_lag1",
                                 "contribution": feat["count_lag1"]}],
                "model_version": "heuristic_fallback"}

    # -- hospital load --------------------------------------------------------
    def predict_hospital(self, feat: dict) -> dict:
        selected = self.metrics.get("hospital", {}).get("selected", "")
        if selected == "persistence_baseline" or ("hospital" not in self.models
                                                  and self.metrics):
            # Honest persistence baseline (selected during training) with a
            # small leading-indicator nudge from recent city demand.
            value = min(1.0, max(0.0, feat["ratio_lag1"]
                                 + 0.004 * feat["city_demand_30m"]))
            return {"value": round(value, 4), "horizon_minutes": 45,
                    "top_factors": [
                        {"feature": "ratio_lag1",
                         "contribution": round(feat["ratio_lag1"], 4)},
                        {"feature": "city_demand_30m",
                         "contribution": round(0.004 * feat["city_demand_30m"], 4)},
                    ],
                    "model_version": "persistence_baseline"}
        if "hospital" in self.models:
            x = np.array([[float(feat[k]) for k in HOSPITAL_FEATURES]])
            model = self.models["hospital"]
            value = float(min(1.0, max(0.0, model.predict(x)[0])))
            factors = top_factors(model, x, HOSPITAL_FEATURES)
            version = self.metrics.get("hospital", {}).get("selected", "ml")
            return {"value": round(value, 4), "horizon_minutes": 45,
                    "top_factors": factors, "model_version": version}
        value = min(1.0, feat["ratio_lag1"] + 0.01 * feat["city_demand_30m"])
        return {"value": round(value, 4), "horizon_minutes": 45,
                "top_factors": [{"feature": "ratio_lag1",
                                 "contribution": feat["ratio_lag1"]}],
                "model_version": "heuristic_fallback"}


@lru_cache
def get_registry() -> ModelRegistry:
    return ModelRegistry()
