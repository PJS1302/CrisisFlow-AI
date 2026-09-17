"""Analytics engine (Phase 5) — Pandas/NumPy analytics over stored history.

Powers the /analytics page, the risk engine's baselines and the EDA notebook.
All functions return JSON-safe structures.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database.models import (EmergencyEvent, HospitalStatusLog,
                                     RoadIncident, TrafficData, WeatherData)

logger = logging.getLogger(__name__)


def _read(session: Session, model, days: float | None = None) -> pd.DataFrame:
    q = select(model)
    if days:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        q = q.where(model.timestamp >= cutoff)  # type: ignore[attr-defined]
    df = pd.read_sql(q, session.bind)
    if not df.empty and "timestamp" in df:
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    return df


def load_frames(session: Session, days: float | None = None) -> dict[str, pd.DataFrame]:
    return {
        "traffic": _read(session, TrafficData, days),
        "weather": _read(session, WeatherData, days),
        "emergencies": _read(session, EmergencyEvent, days),
        "incidents": _read(session, RoadIncident, days),
        "hospital_log": _read(session, HospitalStatusLog, days),
    }


def pearson(df: pd.DataFrame, a: str, b: str) -> float:
    if len(df) < 10 or df[a].std() == 0 or df[b].std() == 0:
        return 0.0
    return round(float(np.corrcoef(df[a], df[b])[0, 1]), 3)


def congestion_by_hour(traffic: pd.DataFrame) -> list[dict]:
    if traffic.empty:
        return []
    g = traffic.groupby(traffic["timestamp"].dt.hour)["congestion_level"].mean()
    return [{"hour": int(h), "congestion": round(float(v), 3)} for h, v in g.items()]


def rain_vs_speed(traffic: pd.DataFrame, weather: pd.DataFrame) -> dict:
    if traffic.empty or weather.empty:
        return {"correlation": 0.0, "points": []}
    w = weather[["timestamp", "zone_id", "rainfall"]]
    m = traffic.merge(w, on=["timestamp", "zone_id"], how="inner")
    if m.empty:
        return {"correlation": 0.0, "points": []}
    sample = m[["rainfall", "average_speed"]].rename(
        columns={"rainfall": "rainfall", "average_speed": "speed"})
    if len(sample) > 400:
        sample = sample.sample(400, random_state=7)
    return {"correlation": pearson(m, "rainfall", "average_speed"),
            "points": sample.round(2).to_dict(orient="records")}


def incidents_by_condition(weather: pd.DataFrame, incidents: pd.DataFrame) -> list[dict]:
    if weather.empty or incidents.empty:
        return []
    w = weather[["timestamp", "zone_id", "weather_condition"]]
    m = incidents.merge(w, on=["timestamp", "zone_id"], how="inner")
    if m.empty:
        return []
    counts = m.groupby("weather_condition").size()
    return [{"condition": str(c), "incidents": int(n)} for c, n in counts.items()]


def emergencies_by_zone(emergencies: pd.DataFrame) -> list[dict]:
    if emergencies.empty:
        return []
    g = emergencies.groupby("zone_id").size()
    sev = emergencies.groupby(["zone_id", "severity"]).size().unstack(fill_value=0)
    out = []
    for zone, n in g.items():
        row = {"zone_id": zone, "count": int(n)}
        for s in ("LOW", "MEDIUM", "HIGH", "CRITICAL"):
            row[s.lower()] = int(sev.get(s, {}).get(zone, 0)) if s in sev else 0
        out.append(row)
    return out


def hospital_occupancy_trend(hospital_log: pd.DataFrame) -> list[dict]:
    if hospital_log.empty:
        return []
    df = hospital_log.copy()
    df["ratio"] = df["emergency_occupancy"] / df["emergency_capacity"].clip(lower=1)
    g = df.groupby(df["timestamp"].dt.floor("15min"))["ratio"].mean()
    return [{"time": str(t), "ratio": round(float(v), 3)} for t, v in g.items()]


def response_time_stats(traffic: pd.DataFrame) -> dict:
    if traffic.empty:
        return {"avg_congestion": 0.0, "peak_congestion": 0.0}
    return {"avg_congestion": round(float(traffic["congestion_level"].mean()), 3),
            "peak_congestion": round(float(traffic["congestion_level"].max()), 3)}


def compute_baselines(session: Session, days: float = 7) -> dict:
    """Rolling baselines used by the risk engine + anomaly detection.

    demand: per zone x hour -> mean/std of request counts (per 30 min window
    estimated from hourly counts / 2). speed: per zone x hour mean.
    occupancy: per hospital mean ratio.
    """
    frames = load_frames(session, days=days)
    em, traffic, hlog = frames["emergencies"], frames["traffic"], frames["hospital_log"]

    demand: dict[str, dict] = {}
    if not em.empty:
        em = em.copy()
        em["hour"] = em["timestamp"].dt.hour
        counts = em.groupby(["zone_id", "hour"]).size().rename("n").reset_index()
        for _, row in counts.iterrows():
            demand.setdefault(row["zone_id"], {})[int(row["hour"])] = {
                "mean": round(float(row["n"]) / days / 2.0, 2),  # per 30-min
                "std": round(float(row["n"]) / days / 4.0, 2)}
        # ensure every zone/hour exists
        for z in demand:
            for h in range(24):
                demand[z].setdefault(h, {"mean": 1.0, "std": 1.0})

    speed: dict[str, dict] = {}
    if not traffic.empty:
        t = traffic.copy()
        t["hour"] = t["timestamp"].dt.hour
        g = t.groupby(["zone_id", "hour"])["average_speed"].mean()
        for (z, h), v in g.items():
            speed.setdefault(z, {})[int(h)] = round(float(v), 2)

    occupancy: dict[int, float] = {}
    if not hlog.empty:
        hlog = hlog.copy()
        hlog["ratio"] = hlog["emergency_occupancy"] / hlog["emergency_capacity"].clip(lower=1)
        for hid, v in hlog.groupby("hospital_id")["ratio"].mean().items():
            occupancy[int(hid)] = round(float(v), 3)

    return {"demand": demand, "speed": speed, "occupancy": occupancy,
            "days": days, "computed_at": datetime.now(timezone.utc).isoformat()}


def summary(session: Session, days: float = 3) -> dict:
    f = load_frames(session, days=days)
    return {
        "days": days,
        "congestion_by_hour": congestion_by_hour(f["traffic"]),
        "rain_vs_speed": rain_vs_speed(f["traffic"], f["weather"]),
        "incidents_by_condition": incidents_by_condition(f["weather"], f["incidents"]),
        "emergencies_by_zone": emergencies_by_zone(f["emergencies"]),
        "hospital_occupancy_trend": hospital_occupancy_trend(f["hospital_log"]),
        "response": response_time_stats(f["traffic"]),
        "row_counts": {k: len(v) for k, v in f.items()},
    }
