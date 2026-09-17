"""Orchestrator — the real-time pipeline heart.

Every tick (default: 1 simulated minute per cycle):
    simulate -> ingest/clean/persist -> analytics baselines -> ML predictions
    -> anomaly detection -> risk scoring -> OR-Tools allocation -> decision
    engine -> persistence -> WebSocket broadcast

Runs as an asyncio background task in the FastAPI lifespan (skipped in tests,
which drive cycle() manually).
"""

from __future__ import annotations

import asyncio
import logging
from collections import deque
from datetime import datetime, timedelta, timezone
from typing import Any

from backend.core.config import get_settings
from backend.core.constants import ZONE_BY_ID, risk_level
from backend.database.init_db import init_db
from backend.database.session import SessionLocal
from backend.decision_engine import engine as decision_engine
from backend.decision_engine.risk import (compute_zone_risk, load_weights,
                                          traffic_risk)
from backend.ml.anomaly import AnomalyDetector
from backend.ml.registry import get_registry
from backend.optimization import allocator
from backend.analytics.engine import compute_baselines
from backend.database.models import Prediction, Recommendation
from backend.services.ingestion import (clean, persist, persist_emergencies,
                                        persist_incidents, sync_current_state)
from backend.services.hub import ConnectionHub
from backend.simulator import collect
from backend.simulator import ambulances as amb_sim
from backend.simulator.state import SimulationState
from backend.simulator import step as sim_step

logger = logging.getLogger(__name__)

SEV_W = {"LOW": 1.0, "MEDIUM": 1.6, "HIGH": 2.4, "CRITICAL": 3.5}


class Orchestrator:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.state = SimulationState(seed=42)
        self.registry = get_registry()
        self.hub = ConnectionHub()
        self.detector = AnomalyDetector(self._default_baselines())
        self.baselines: dict = self._default_baselines()
        self.risk_weights = load_weights()

        self.zone_congestion_hist: dict[str, deque] = {
            z: deque(maxlen=8) for z in self.state.zones}
        self.prev_hospital_ratio: dict[int, float] = {
            h.id: h.emergency_occupancy / max(h.emergency_capacity, 1)
            for h in self.state.hospitals}

        self.last_risks: dict[str, dict] = {}
        self.last_predictions: dict[str, dict] = {}
        self.last_hospitals: list[dict] = []
        self.last_anomalies: list[dict] = []
        self.last_allocation: dict | None = None
        self.last_recommendations: list[dict] = []
        self.feed: deque[dict] = deque(maxlen=60)
        self._rec_seen: deque[tuple] = deque(maxlen=200)
        self._cycle = 0
        self._task: asyncio.Task | None = None

    # ------------------------------------------------------------------ cycle
    def cycle(self) -> dict:
        """One full DATA -> DECISION pipeline pass. Returns cycle summary."""
        s, dt = self.state, 1.0
        sim_step(s, dt)

        # --- ingestion -----------------------------------------------------
        with SessionLocal() as db:
            t_df, _ = clean(_to_df(collect.traffic_rows(s)), "traffic_data")
            w_df, _ = clean(_to_df(collect.weather_rows(s)), "weather_data")
            h_df, _ = clean(_to_df(collect.hospital_rows(s)), "hospital_status_log")
            persist(db, t_df, "traffic_data")
            persist(db, w_df, "weather_data")
            persist(db, h_df, "hospital_status_log")
            em_rows = collect.emergency_rows(s)
            inc_rows = collect.incident_rows(s)
            persist_emergencies(db, em_rows)
            persist_incidents(db, inc_rows)
            sync_current_state(db, s)
            db.commit()

            # refresh baselines every 60 cycles (~1h sim time)
            if self._cycle % 60 == 0:
                try:
                    self.baselines = compute_baselines(db, days=7)
                    self.detector = AnomalyDetector(self.baselines)
                except Exception as exc:
                    logger.warning("baseline refresh failed: %s", exc)

            # --- predictions ----------------------------------------------------
            hour = s.now.hour
            preds_by_zone: dict[str, dict] = {}
            for zid, zs in s.zones.items():
                feats = self._zone_features(zid)
                congestion = self.registry.predict_congestion(feats["congestion"])
                demand = self.registry.predict_demand(feats["demand"])
                preds_by_zone[zid] = {"congestion": congestion, "demand": demand}
                self.zone_congestion_hist[zid].append(zs.traffic["congestion"])

            hospitals_out = []
            for h in s.hospitals:
                ratio = h.emergency_occupancy / max(h.emergency_capacity, 1)
                hf = self._hospital_features(h, ratio)
                hpred = self.registry.predict_hospital(hf)
                hospitals_out.append({
                    "hospital_id": h.id, "name": h.name, "zone_id": h.zone_id,
                    "total_beds": h.total_beds, "occupied_beds": h.occupied_beds,
                    "emergency_capacity": h.emergency_capacity,
                    "emergency_occupancy": h.emergency_occupancy,
                    "occupancy_ratio": round(ratio, 3),
                    "predicted_ratio": hpred["value"],
                    "prediction": hpred,
                })
            self.last_hospitals = hospitals_out
            self.prev_hospital_ratio = {h["hospital_id"]: h["occupancy_ratio"]
                                        for h in hospitals_out}

            # --- anomaly detection ------------------------------------------------
            zones_for_anom = [{
                "zone_id": zid, "requests_30m": s.requests_last_minutes(30, zid),
                "speed": zs.traffic["speed"], "congestion": zs.traffic["congestion"],
            } for zid, zs in s.zones.items()]
            hosp_for_anom = [{"hospital_id": h["hospital_id"],
                              "occupancy_ratio": h["occupancy_ratio"]}
                             for h in hospitals_out]
            self.last_anomalies = self.detector.detect(hour, zones_for_anom, hosp_for_anom)

            # --- risk scoring -------------------------------------------------------
            self.risk_weights = load_weights()
            risks: dict[str, dict] = {}
            for zid, zs in s.zones.items():
                zone_dict = self._zone_risk_dict(zid, preds_by_zone[zid], hospitals_out)
                base_speed = self.baselines["speed"].get(zid, {}).get(hour, zs.traffic["free_flow"])
                exp_demand = self.baselines["demand"].get(zid, {}).get(
                    hour, {"mean": 3.0, "std": 1.0})["mean"]
                risks[zid] = compute_zone_risk(zone_dict, base_speed, exp_demand,
                                               self.risk_weights)
            self.last_risks = risks
            self.last_predictions = preds_by_zone

            # --- optimization + dispatch --------------------------------------------
            open_em = [e for e in s.emergencies if e.status == "OPEN"]
            avail = s.available_ambulances()
            allocation_dict = None
            if open_em and avail:
                em_dicts = [{"id": e.id, "zone_id": e.zone_id, "severity": e.severity,
                             "lat": e.lat, "lng": e.lng} for e in open_em]
                amb_dicts = [{"code": a.code, "lat": a.lat, "lng": a.lng} for a in avail]
                mult = max(zs.traffic["response_multiplier"] for zs in s.zones.values())
                hosp_free = [{"id": h.id, "name": h.name, "lat": h.lat, "lng": h.lng,
                              "free_emergency_capacity":
                                  h.emergency_capacity - h.emergency_occupancy}
                             for h in s.hospitals]
                result = allocator.allocate(em_dicts, amb_dicts, hosp_free, mult)
                self.last_allocation = {
                    "solver": result.solver,
                    "assignments": result.assignments,
                    "unassigned": result.unassigned}
                allocation_dict = {"solver": result.solver,
                                   "assignments": result.assignments,
                                   "unassigned": result.unassigned}
                self._apply_assignments(result.assignments)
            elif open_em and not avail:
                self.last_allocation = {"solver": allocator.__name__ if False else ("ortools-cpsat" if allocator.ORTOOLS_AVAILABLE else "scipy-hungarian"),
                                        "assignments": [],
                                        "unassigned": [{"emergency_id": e.id,
                                                        "zone_id": e.zone_id,
                                                        "severity": e.severity,
                                                        "reason": "no ambulance available"} for e in open_em]}
                allocation_dict = self.last_allocation
            else:
                self.last_allocation = None

            # --- decision engine ------------------------------------------------------
            snapshot = self._mini_snapshot(preds_by_zone, hospitals_out)
            recs = decision_engine.generate(snapshot, risks,
                                            self.last_anomalies, allocation_dict)
            new_recs = []
            for r in recs:
                key = (r["recommendation_type"], r.get("zone_id"), r["action"])
                if key in self._rec_seen:
                    continue
                self._rec_seen.append(key)
                db.add(Recommendation(
                    timestamp=s.now, zone_id=r.get("zone_id"),
                    recommendation_type=r["recommendation_type"],
                    priority=r["priority"], action=r["action"], reason=r["reason"],
                    expected_impact=r.get("expected_impact")))
                new_recs.append(r)
            self.last_recommendations = recs
            if new_recs:
                db.commit()

            # --- persist predictions periodically ----------------------------------------
            if self._cycle % 5 == 0:
                self._persist_predictions(db, preds_by_zone, hospitals_out)

        # --- feed + broadcast ---------------------------------------------------------
        self._update_feed(em_rows, inc_rows, new_recs, self.last_anomalies)
        self._broadcast(em_rows, new_recs)
        self._cycle += 1
        return {"cycle": self._cycle, "sim_time": s.now.isoformat(),
                "new_emergencies": len(em_rows), "new_recommendations": len(new_recs)}

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _default_baselines() -> dict:
        demand = {z: {h: {"mean": 3.0, "std": 1.5} for h in range(24)}
                  for z in "ABCDEF"}
        speed = {z: {h: 40.0 for h in range(24)} for z in "ABCDEF"}
        return {"demand": demand, "speed": speed,
                "occupancy": {h.id: 0.5 for h in HOSPITALS_STATE()} , "days": 0}

    def _zone_features(self, zid: str) -> dict:
        zs = self.state.zones[zid]
        w, t = zs.weather, zs.traffic
        hour = self.state.now.hour + self.state.now.minute / 60.0
        hist = self.zone_congestion_hist[zid]
        lag1 = hist[-1] if hist else t["congestion"]
        ma3 = sum(list(hist)[-3:]) / max(len(list(hist)[-3:]), 1) if hist else lag1
        inc_15 = len([i for i in self.state.active_incidents(zid)
                      if i.started_at >= self.state.now - timedelta(minutes=15)])
        congestion = {
            "vehicle_count": t["volume"], "average_speed": t["speed"],
            "congestion_lag1": lag1, "congestion_ma3": ma3,
            "rainfall": w["rainfall"], "humidity": w["humidity"],
            "wind_speed": w["wind_speed"], "incident_count_15m": inc_15,
            "hour_sin": __import__("math").sin(2 * 3.14159 * hour / 24),
            "hour_cos": __import__("math").cos(2 * 3.14159 * hour / 24),
            "is_rush": int(8 <= hour < 11 or 17 <= hour < 21),
            "dow": self.state.now.weekday(),
        }
        c30 = self.state.requests_last_minutes(30, zid)
        c30_60 = self.state.requests_last_minutes(60, zid) - c30
        c60_90 = self.state.requests_last_minutes(90, zid) - c30 - c30_60
        exp = self.baselines["demand"].get(zid, {}).get(
            self.state.now.hour, {"mean": 3.0})["mean"]
        demand = {
            "count_lag1": c30, "count_lag2": c30_60,
            "count_same_hour_yesterday": exp,
            "count_ma3": (c30 + c30_60 + max(c60_90, 0)) / 3,
            "rainfall": w["rainfall"], "congestion": t["congestion"],
            "incident_count": len(self.state.active_incidents(zid)),
            "hour_sin": congestion["hour_sin"], "hour_cos": congestion["hour_cos"],
            "is_rush": congestion["is_rush"], "is_weekend": int(self.state.now.weekday() >= 5),
            "dow": congestion["dow"],
        }
        return {"congestion": congestion, "demand": demand}

    def _hospital_features(self, h, ratio: float) -> dict:
        import math
        hour = self.state.now.hour + self.state.now.minute / 60.0
        prev = self.prev_hospital_ratio.get(h.id, ratio)
        zs = self.state.zones[h.zone_id]
        return {
            "ratio_lag1": prev,
            "ratio_ma2": (ratio + prev) / 2,
            "city_demand_30m": self.state.requests_last_minutes(30),
            "city_demand_60m": self.state.requests_last_minutes(60),
            "rainfall": zs.weather["rainfall"],
            "congestion": zs.traffic["congestion"],
            "hour_sin": math.sin(2 * math.pi * hour / 24),
            "hour_cos": math.cos(2 * math.pi * hour / 24),
            "dow": self.state.now.weekday(),
        }

    def _zone_risk_dict(self, zid: str, preds: dict, hospitals_out: list[dict]) -> dict:
        zs = self.state.zones[zid]
        meta = ZONE_BY_ID[zid]
        hour = self.state.now.hour
        hosp_here = [h for h in hospitals_out if h["zone_id"] == zid]
        occ = hosp_here[0]["occupancy_ratio"] if hosp_here else 0.5
        predic_h = hosp_here[0]["predicted_ratio"] if hosp_here else occ
        return {
            "zone_id": zid, "congestion": zs.traffic["congestion"],
            "speed": zs.traffic["speed"],
            "rainfall": zs.weather["rainfall"], "condition": zs.weather["condition"],
            "requests_30m": self.state.requests_last_minutes(30, zid),
            "predicted_demand_30m": preds["demand"]["value"],
            "occupancy_ratio": occ, "predicted_hospital_ratio": predic_h,
            "incidents": [{"severity": i.severity, "blockage": i.blockage}
                          for i in self.state.active_incidents(zid)],
            "_meta": meta,
        }

    def _apply_assignments(self, assignments: list[dict]) -> None:
        by_id = {e.id: e for e in self.state.emergencies}
        by_code = {a.code: a for a in self.state.ambulances}
        for a in assignments:
            em = by_id.get(a["emergency_id"])
            amb = by_code.get(a["ambulance_code"])
            if em and amb and amb.status == "AVAILABLE":
                amb.status = "EN_ROUTE"
                amb.job = em
                amb.timer_min = a["eta_minutes"]
                em.status = "DISPATCHED"
                em.assigned_ambulance = amb.code
                em.hospital_id = a.get("hospital_id")

    def _persist_predictions(self, db, preds_by_zone, hospitals_out) -> None:
        now = self.state.now
        for zid, p in preds_by_zone.items():
            db.add(Prediction(timestamp=now, zone_id=zid, risk_type="CONGESTION",
                              probability=p["congestion"]["probability"],
                              prediction_horizon=30,
                              model_version=p["congestion"]["model_version"],
                              top_factors=p["congestion"]["top_factors"]))
            db.add(Prediction(timestamp=now, zone_id=zid, risk_type="EMERGENCY_DEMAND",
                              value=p["demand"]["value"], prediction_horizon=30,
                              model_version=p["demand"]["model_version"],
                              top_factors=p["demand"]["top_factors"]))
        for h in hospitals_out:
            db.add(Prediction(timestamp=now, zone_id=h["zone_id"],
                              risk_type="HOSPITAL_LOAD",
                              value=h["predicted_ratio"], prediction_horizon=45,
                              model_version=h["prediction"]["model_version"],
                              top_factors=h["prediction"]["top_factors"]))
        db.commit()

    def _mini_snapshot(self, preds_by_zone, hospitals_out) -> dict:
        return {"predictions": preds_by_zone,
                "hospitals": hospitals_out,
                "anomalies": self.last_anomalies}

    def _update_feed(self, em_rows, inc_rows, new_recs, anomalies) -> None:
        for e in em_rows[-6:]:
            self.feed.appendleft({"time": self.state.now.isoformat(),
                                  "kind": "EMERGENCY",
                                  "text": f"{e['severity']} {e['event_type']} in Zone {e['zone_id']}"})
        for i in inc_rows[-4:]:
            self.feed.appendleft({"time": self.state.now.isoformat(),
                                  "kind": "INCIDENT",
                                  "text": f"{i['severity']} {i['incident_type']} in Zone {i['zone_id']}"})
        for r in new_recs[:4]:
            self.feed.appendleft({"time": self.state.now.isoformat(),
                                  "kind": "AI", "text": r["action"]})
        for a in anomalies[:3]:
            self.feed.appendleft({"time": self.state.now.isoformat(),
                                  "kind": "ANOMALY", "text": a["reason"]})

    def _broadcast(self, em_rows, new_recs) -> None:
        if self.hub.connections == 0:
            return
        s = self.state
        zones_traffic = {zid: {"speed": zs.traffic["speed"],
                               "congestion": zs.traffic["congestion"],
                               "volume": zs.traffic["volume"]}
                         for zid, zs in s.zones.items()}
        self.hub.publish("traffic_update", zones_traffic)
        self.hub.publish("weather_update", {
            zid: {"condition": zs.weather["condition"],
                  "rainfall": round(zs.weather["rainfall"], 1),
                  "temperature": round(zs.weather["temperature"], 1)}
            for zid, zs in s.zones.items()})
        if em_rows:
            self.hub.publish("emergency_update", [
                {"id": e["external_id"], "zone_id": e["zone_id"],
                 "type": e["event_type"], "severity": e["severity"]}
                for e in em_rows[-10:]])
        self.hub.publish("hospital_update", [
            {"id": h.id, "name": h.name,
             "occupancy_ratio": round(h.emergency_occupancy / max(h.emergency_capacity, 1), 3),
             "emergency_occupancy": h.emergency_occupancy,
             "emergency_capacity": h.emergency_capacity}
            for h in s.hospitals])
        self.hub.publish("risk_update", {
            zid: {"overall": r["overall"], "level": r["level"]}
            for zid, r in self.last_risks.items()})
        self.hub.publish("prediction_update", {
            zid: {"congestion_probability": p["congestion"]["probability"],
                  "demand_next_30m": p["demand"]["value"]}
            for zid, p in self.last_predictions.items()})
        if new_recs:
            self.hub.publish("recommendation_update", new_recs)

    # ------------------------------------------------------------------ snapshot
    def snapshot(self) -> dict:
        s = self.state
        zones = []
        for zid, zs in s.zones.items():
            risk = self.last_risks.get(zid, {})
            preds = self.last_predictions.get(zid, {})
            zones.append({
                "zone_id": zid, "name": ZONE_BY_ID[zid]["name"],
                "lat": ZONE_BY_ID[zid]["lat"], "lng": ZONE_BY_ID[zid]["lng"],
                "congestion": zs.traffic["congestion"],
                "speed": round(zs.traffic["speed"], 1),
                "volume": zs.traffic["volume"],
                "condition": zs.weather["condition"],
                "rainfall": round(zs.weather["rainfall"], 1),
                "temperature": round(zs.weather["temperature"], 1),
                "requests_30m": s.requests_last_minutes(30, zid),
                "active_incidents": len(s.active_incidents(zid)),
                "risk": {"overall": risk.get("overall", 0),
                         "level": risk.get("level", "LOW"),
                         "sub_risks": risk.get("sub_risks", {}),
                         "contributions": risk.get("contributions", {})},
                "predictions": {
                    "congestion": preds.get("congestion", {}),
                    "demand": preds.get("demand", {})},
            })
        hospitals = [{
            "hospital_id": h.id, "name": h.name, "zone_id": h.zone_id,
            "total_beds": h.total_beds, "occupied_beds": h.occupied_beds,
            "emergency_capacity": h.emergency_capacity,
            "emergency_occupancy": h.emergency_occupancy,
            "occupancy_ratio": round(h.emergency_occupancy / max(h.emergency_capacity, 1), 3),
        } for h in s.hospitals]
        # enrich with model output when a cycle has already run
        for h in hospitals:
            last = next((x for x in self.last_hospitals
                         if x["hospital_id"] == h["hospital_id"]), None)
            if last:
                h["predicted_ratio"] = last["predicted_ratio"]
        overall = max((z["risk"]["overall"] for z in zones), default=0)
        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "sim_time": s.now.isoformat(),
            "cycle": self._cycle,
            "model_trained": self.registry.trained,
            "solver": ("ortools-cpsat" if allocator.ORTOOLS_AVAILABLE else "scipy-hungarian"),
            "kpis": {
                "overall_risk": round(overall, 1),
                "overall_level": risk_level(overall),
                "avg_congestion_prediction": round(
                    sum(p["congestion"]["probability"] for p in self.last_predictions.values())
                    / max(len(self.last_predictions), 1), 3),
                "demand_next_30m_city": round(
                    sum(p["demand"]["value"] for p in self.last_predictions.values()), 1),
                "hospital_load_avg": round(
                    sum(h["occupancy_ratio"] for h in hospitals) / max(len(hospitals), 1), 3),
            },
            "zones": zones,
            "hospitals": hospitals,
            "ambulances": [{"code": a.code, "zone_id": a.home_zone,
                            "status": a.status, "lat": round(a.lat, 5),
                            "lng": round(a.lng, 5)} for a in s.ambulances],
            "incidents": [{"id": i.id, "zone_id": i.zone_id,
                           "type": i.incident_type, "severity": i.severity,
                           "started_at": i.started_at.isoformat(),
                           "status": i.status}
                          for i in s.incidents if i.status == "ACTIVE"][-20:],
            "anomalies": self.last_anomalies,
            "recommendations": self.last_recommendations,
            "allocation": self.last_allocation,
            "feed": list(self.feed)[:30],
            "disclaimer": "Decision-support prototype. Risk scores are not "
                          "scientifically or medically validated.",
        }

    # ------------------------------------------------------------------ lifecycle
    async def start(self) -> None:
        init_db()
        if not self.registry.trained:
            logger.warning("ML artifacts missing — using documented heuristic "
                           "fallbacks (run scripts/train_models.py for trained models)")
        self._task = asyncio.create_task(self._run())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def _run(self) -> None:
        tick = self.settings.simulation_tick_seconds
        logger.info("Orchestrator started (tick=%.1fs)", tick)
        while True:
            try:
                await asyncio.to_thread(self.cycle)
            except Exception:
                logger.exception("cycle failed")
            await asyncio.sleep(tick)


def HOSPITALS_STATE():
    from backend.core.constants import HOSPITALS
    class _H:
        def __init__(self, d): self.id = d["id"]
    return [_H(h) for h in HOSPITALS]


def _to_df(rows: list[dict]):
    import pandas as pd
    return pd.DataFrame(rows)
