"""Phases 6-9 + 18 gate: training reports, inference, anomalies, explainability."""

import numpy as np
import pandas as pd

from backend.ml.anomaly import AnomalyDetector
from backend.ml.explain import top_factors
from backend.simulator import step
from backend.simulator.state import SimulationState


def _history_minutes(minutes: int = 900, seed: int = 21):
    """Run the real simulator and return DataFrames (fast: ~15 sim hours)."""
    from backend.simulator import collect
    state = SimulationState(seed=seed)
    traffic, weather, hosp, em, inc = [], [], [], [], []
    for _ in range(minutes):
        step(state, 1.0)
        traffic.extend(collect.traffic_rows(state))
        weather.extend(collect.weather_rows(state))
        hosp.extend(collect.hospital_rows(state))
        em.extend(collect.emergency_rows(state))
        inc.extend(collect.incident_rows(state))
    frames = {}
    for name, rows in (("traffic", traffic), ("weather", weather),
                       ("hospital_log", hosp), ("emergencies", em),
                       ("incidents", inc)):
        df = pd.DataFrame(rows)
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
        frames[name] = df
    return frames


def test_congestion_training_produces_metrics_and_selection() -> None:
    from backend.ml.features import build_congestion_dataset
    from backend.ml.train import train_congestion
    f = _history_minutes()
    X, y, _ = build_congestion_dataset(f["traffic"], f["weather"], f["incidents"])
    assert len(X) > 200
    model, report = train_congestion(X, y)
    for cand in report["candidates"].values():
        assert "accuracy" in cand and "f1" in cand and "recall" in cand
    assert report["selected"]
    assert model is not None
    assert "roc_auc" in str(report["selection_rationale"]).lower() or "auc" in str(report["selection_rationale"]).lower()


def test_demand_training_beats_or_keeps_baseline_honestly() -> None:
    from backend.ml.features import build_demand_dataset
    from backend.ml.train import train_demand
    f = _history_minutes()
    X, y = build_demand_dataset(f["emergencies"], f["weather"], f["traffic"],
                                f["incidents"])
    assert len(X) > 50
    model, report = train_demand(X, y)
    assert {"mae", "rmse", "mape"} <= set(report["candidates"][report["selected"]])
    assert "baseline" in report["selection_rationale"].lower()


def test_anomaly_detector_flags_spike() -> None:
    baselines = {"demand": {"B": {h: {"mean": 8.0, "std": 2.0} for h in range(24)}},
                 "speed": {}, "occupancy": {}}
    det = AnomalyDetector(baselines)
    zones = [{"zone_id": "B", "requests_30m": 27, "speed": 40.0, "congestion": 0.4}]
    anomalies = det.detect(10, zones, [])
    spike = [a for a in anomalies if a["type"] == "EMERGENCY_SPIKE"]
    assert spike and spike[0]["observed"] == 27 and spike[0]["expected"] == 8.0


def test_anomaly_detector_quiet_when_normal() -> None:
    baselines = {"demand": {"B": {h: {"mean": 8.0, "std": 2.0} for h in range(24)}},
                 "speed": {"B": {h: 40.0 for h in range(24)}}, "occupancy": {1: 0.5}}
    det = AnomalyDetector(baselines)
    zones = [{"zone_id": "B", "requests_30m": 9, "speed": 39.0, "congestion": 0.3}]
    hosp = [{"hospital_id": 1, "occupancy_ratio": 0.55}]
    assert det.detect(10, zones, hosp) == []


def test_explainability_returns_factors() -> None:
    from sklearn.ensemble import RandomForestClassifier
    rng = np.random.default_rng(0)
    X = rng.normal(size=(200, 4))
    y = (X[:, 0] + X[:, 1] > 0).astype(int)
    model = RandomForestClassifier(n_estimators=20, random_state=0).fit(X, y)
    factors = top_factors(model, X[0], ["f0", "f1", "f2", "f3"], k=3)
    assert len(factors) == 3
    assert factors[0]["feature"] in ("f0", "f1")  # the informative features win
    assert all("contribution" in f for f in factors)
