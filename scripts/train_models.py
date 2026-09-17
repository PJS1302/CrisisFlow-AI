#!/usr/bin/env python3
"""Train all CrisisFlow models and save artifacts + metrics.

Usage (from repo root):
    python scripts/generate_history.py          # data first
    python scripts/train_models.py

Artifacts: models/{congestion,demand,hospital,anomaly_iforest}.joblib
           models/metrics.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from backend.ml import train as ml_train  # noqa: E402
from backend.ml.features import (build_congestion_dataset,  # noqa: E402
                                 build_demand_dataset,
                                 build_hospital_dataset)

DATA = REPO_ROOT / "datasets"
MODELS = REPO_ROOT / "models"


def load(name: str) -> pd.DataFrame:
    df = pd.read_parquet(DATA / f"history_{name}.parquet")
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    return df


def main() -> None:
    print("Loading history from datasets/ ...")
    traffic = load("traffic")
    weather = load("weather")
    hlog = load("hospital_log")
    emergencies = load("emergencies")
    incidents = load("incidents")
    print(f"  traffic={len(traffic)} weather={len(weather)} emergencies={len(emergencies)} "
          f"incidents={len(incidents)} hospital_log={len(hlog)}")

    reports: dict = {}
    models: dict = {}

    print("\n[1/4] Congestion prediction (Phase 6) ...")
    X, y, _ = build_congestion_dataset(traffic, weather, incidents)
    print(f"  dataset: {len(X)} rows, positive rate {y.mean():.2%}")
    models["congestion"], reports["congestion"] = ml_train.train_congestion(X, y)
    _print_metrics(reports["congestion"]["candidates"],
                   reports["congestion"]["selected"])

    print("\n[2/4] Emergency demand forecast (Phase 7) ...")
    X, y = build_demand_dataset(emergencies, weather, traffic, incidents)
    print(f"  dataset: {len(X)} rows")
    models["demand"], reports["demand"] = ml_train.train_demand(X, y)
    _print_metrics(reports["demand"]["candidates"], reports["demand"]["selected"])

    print("\n[3/4] Hospital load forecast (Phase 8) ...")
    X, y = build_hospital_dataset(hlog, emergencies, weather, traffic)
    print(f"  dataset: {len(X)} rows")
    models["hospital"], reports["hospital"] = ml_train.train_hospital(X, y)
    _print_metrics(reports["hospital"]["candidates"], reports["hospital"]["selected"])

    print("\n[4/4] Anomaly detection — Isolation Forest (Phase 9) ...")
    # matrix aligned with live detection: [requests_30m, congestion, occupancy]
    em = emergencies.copy()
    em["bucket"] = em["timestamp"].dt.floor("30min")
    demand_b = em.groupby(["zone_id", "bucket"]).size().rename("requests").reset_index()
    tr = traffic.copy()
    tr["bucket"] = tr["timestamp"].dt.floor("30min")
    cong_b = tr.groupby("bucket")["congestion_level"].mean().rename("congestion")
    hl = hlog.copy()
    hl["bucket"] = hl["timestamp"].dt.floor("30min")
    hl["ratio"] = hl["emergency_occupancy"] / hl["emergency_capacity"].clip(lower=1)
    occ_b = hl.groupby("bucket")["ratio"].mean().rename("occupancy")
    m = demand_b.merge(cong_b, on="bucket", how="left") \
                .merge(occ_b, on="bucket", how="left").dropna()
    X_anom = m[["requests", "congestion", "occupancy"]].to_numpy(dtype=float)
    reports["anomaly"] = ml_train.train_anomaly(X_anom, MODELS)
    print(f"  IsolationForest trained on {len(X_anom)} 30-min buckets")

    # models dict holds only selected/fallback models -> artifacts
    artifacts = {}
    for name in ("congestion", "demand", "hospital"):
        mdl = models[name]
        if isinstance(mdl, tuple):  # (model, metadata)
            mdl = mdl[0]
        artifacts[name] = mdl
    ml_train.save_artifacts(MODELS, artifacts, reports)

    print("\nSelection summary:")
    for k in ("congestion", "demand", "hospital"):
        print(f"  {k:10s} -> {reports[k]['selected']}")
        print(f"             {reports[k]['selection_rationale']}")
    print(f"\nArtifacts written to {MODELS}/  (metrics.json included)")


def _print_metrics(candidates: dict, selected: str) -> None:
    for name, m in candidates.items():
        mark = " <-- selected" if name == selected else ""
        print(f"  {name:26s} {m}{mark}")


if __name__ == "__main__":
    main()
