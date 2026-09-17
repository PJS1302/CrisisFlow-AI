"""What-if simulation service (Phase 17).

Applies user-defined condition changes to the CURRENT live feature vectors,
re-runs the real models, and returns before/after risk + predictions +
newly-triggered recommendations. Uses the same ModelRegistry + risk engine as
the live cycle — no separate fake math.
"""

from __future__ import annotations

import math
from typing import Any

from backend.decision_engine import engine as decision_engine
from backend.decision_engine.risk import compute_zone_risk
from backend.services.orchestrator import Orchestrator


def _mod_features(feat: dict, rain_pct: float, traffic_pct: float,
                  closures: float, demand_pct: float) -> dict:
    f = dict(feat)
    f["rainfall"] = feat["rainfall"] * (1 + rain_pct / 100.0)
    if "vehicle_count" in feat:                      # congestion feature vector
        f["vehicle_count"] = int(feat["vehicle_count"] * (1 + traffic_pct / 100.0))
        f["average_speed"] = feat["average_speed"] / (1 + max(0.0, traffic_pct) / 200.0)
        f["congestion_lag1"] = min(1.0, feat["congestion_lag1"]
                                   * (1 + max(0.0, traffic_pct) / 150.0))
    if "incident_count_15m" in feat:                 # congestion feature vector
        f["incident_count_15m"] = feat["incident_count_15m"] + closures
    if "count_lag1" in feat:                         # demand feature vector
        f["incident_count"] = feat["incident_count"] + closures
        for k in ("count_lag1", "count_lag2", "count_ma3"):
            f[k] = feat[k] * (1 + max(-100.0, demand_pct) / 100.0)
    return f


def whatif(orch: Orchestrator, rain_pct: float = 0, traffic_pct: float = 0,
           closures: int = 0, demand_pct: float = 0,
           zone_id: str | None = None) -> dict[str, Any]:
    s = orch.state
    hour = s.now.hour
    zones = [zone_id] if zone_id else list(s.zones)
    before, after, new_recs = {}, {}, []

    fake_predictions: dict[str, dict] = {}
    for zid in zones:
        zs = s.zones[zid]
        feats = orch._zone_features(zid)  # noqa: SLF001 - same-package service

        # --- BEFORE (current model outputs, cached from last cycle) ---
        preds_now = orch.last_predictions.get(zid) or {
            "congestion": orch.registry.predict_congestion(feats["congestion"]),
            "demand": orch.registry.predict_demand(feats["demand"])}
        zone_now = orch._zone_risk_dict(zid, preds_now,
                                        orch.snapshot()["hospitals"])
        base_speed = orch.baselines["speed"].get(zid, {}).get(hour, zs.traffic["free_flow"])
        exp_demand = orch.baselines["demand"].get(zid, {}).get(
            hour, {"mean": 3.0})["mean"]
        risk_now = compute_zone_risk(zone_now, base_speed, exp_demand,
                                     orch.risk_weights)
        before[zid] = _pack(preds_now, risk_now)

        # --- AFTER (modified features through the SAME models) ---
        feats_mod = {"congestion": _mod_features(
            feats["congestion"], rain_pct, traffic_pct, closures, demand_pct),
            "demand": _mod_features(
            feats["demand"], rain_pct, traffic_pct, closures, demand_pct)}
        preds_mod = {"congestion": orch.registry.predict_congestion(feats_mod["congestion"]),
                     "demand": orch.registry.predict_demand(feats_mod["demand"])}
        zone_mod = dict(zone_now)
        zone_mod["rainfall"] = zone_now["rainfall"] * (1 + rain_pct / 100.0)
        zone_mod["requests_30m"] = int(zone_now["requests_30m"]
                                       * (1 + max(0.0, demand_pct) / 100.0))
        zone_mod["predicted_demand_30m"] = preds_mod["demand"]["value"]
        zone_mod["congestion"] = min(1.0, zone_now["congestion"]
                                     * (1 + max(0.0, traffic_pct) / 150.0))
        zone_mod["incidents"] = list(zone_now["incidents"]) + [
            {"severity": "HIGH", "blockage": 0.38} for _ in range(int(closures))]
        risk_mod = compute_zone_risk(zone_mod, base_speed, exp_demand,
                                     orch.risk_weights)
        after[zid] = _pack(preds_mod, risk_mod)
        fake_predictions[zid] = preds_mod

    # recommendations that WOULD trigger under the modified conditions
    mini = {"predictions": fake_predictions,
            "hospitals": orch.snapshot()["hospitals"], "anomalies": []}
    risks_mod = {z: after[z]["risk_full"] for z in after}
    new_recs = decision_engine.generate(mini, risks_mod, [], None)

    return {
        "inputs": {"rain_pct": rain_pct, "traffic_pct": traffic_pct,
                   "closures": closures, "demand_pct": demand_pct,
                   "zone_id": zone_id},
        "before": before, "after": after,
        "recommendations_after": new_recs[:6],
        "disclaimer": "What-if results come from the same trained models and "
                      "risk engine; prototype decision-support only.",
    }


def _pack(preds: dict, risk: dict) -> dict:
    return {
        "congestion_probability": preds["congestion"]["probability"],
        "demand_next_30m": preds["demand"]["value"],
        "risk": risk["overall"], "level": risk["level"],
        "sub_risks": risk["sub_risks"],
        "risk_full": risk,
    }
