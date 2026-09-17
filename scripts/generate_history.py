#!/usr/bin/env python3
"""Generate correlated simulation history for ML training + EDA.

Usage (from repo root):
    python scripts/generate_history.py [--days 14]

Writes Parquet files to datasets/ (traffic, weather, emergencies, incidents,
hospital_log) after running them through the real ingestion cleaning pipeline.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

import pandas as pd  # noqa: E402

from backend.simulator import collect, step  # noqa: E402
from backend.simulator.state import SimulationState  # noqa: E402
from backend.services.ingestion import clean  # noqa: E402

OUT_DIR = REPO_ROOT / "datasets"


def generate(days: int, seed: int = 7) -> None:
    t0 = time.time()
    state = SimulationState(seed=seed)

    traffic, weather, hosp_log, emergencies, incidents = [], [], [], [], []
    total = days * 24 * 60
    print(f"Generating {days} simulated days ({total} minutes) ...")

    for i in range(total):
        step(state, 1.0)
        # dispatch open emergencies (greedy nearest-available, as in live mode)
        for em in state.emergencies:
            if em.status == "OPEN":
                from backend.simulator import ambulances as amb_sim
                amb_sim.dispatch(state, em)
        traffic.extend(collect.traffic_rows(state))
        weather.extend(collect.weather_rows(state))
        hosp_log.extend(collect.hospital_rows(state))
        emergencies.extend(collect.emergency_rows(state))
        incidents.extend(collect.incident_rows(state))
        if (i + 1) % 4320 == 0:  # progress every 3 sim days
            print(f"  ... day {((i + 1) // 1440)}/{days}  "
                  f"({time.time() - t0:.0f}s elapsed)")

    frames = {
        "traffic": pd.DataFrame(traffic),
        "weather": pd.DataFrame(weather),
        "hospital_log": pd.DataFrame(hosp_log),
        "emergencies": pd.DataFrame(emergencies),
        "incidents": pd.DataFrame(incidents),
    }
    reports = {}
    OUT_DIR.mkdir(exist_ok=True)
    for name, df in frames.items():
        schema_map = {"traffic": "traffic_data", "weather": "weather_data",
                      "hospital_log": "hospital_status_log"}
        if name in schema_map:
            df, report = clean(df, schema_map[name])
            reports[name] = report
        df.to_parquet(OUT_DIR / f"history_{name}.parquet", index=False)
        print(f"  wrote history_{name}.parquet  rows={len(df)}")

    meta = {"days": days, "seed": seed,
            "generated_at": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()),
            "cleaning_reports": reports,
            "totals": {k: len(v) for k, v in frames.items()}}
    (OUT_DIR / "history_meta.json").write_text(json.dumps(meta, indent=2))
    print(f"Done in {time.time() - t0:.0f}s -> {OUT_DIR}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=14)
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()
    generate(args.days, args.seed)
