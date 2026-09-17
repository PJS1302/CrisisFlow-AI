"""Phase 5 gate: analytics engine reproduces the simulator's correlations."""

from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from backend.analytics.engine import (congestion_by_hour, incidents_by_condition,
                                      pearson, rain_vs_speed)


def _frames(n_days: int = 3):
    rng = np.random.default_rng(4)
    rows_t, rows_w, rows_i = [], [], []
    start = datetime(2026, 9, 1, tzinfo=timezone.utc)
    for i in range(n_days * 24 * 12):  # 5-min grid
        ts = start + timedelta(minutes=5 * i)
        for z in "AB":
            rain = max(0.0, rng.normal(4, 6))
            speed = 45 - 1.1 * rain + rng.normal(0, 2)
            rows_t.append({"timestamp": ts, "zone_id": z, "vehicle_count": 400,
                           "average_speed": speed, "congestion_level": min(1, 0.02 * rain)})
            rows_w.append({"timestamp": ts, "zone_id": z, "temperature": 28,
                           "rainfall": rain, "humidity": 70, "wind_speed": 8,
                           "weather_condition": "RAIN" if rain > 3 else "CLEAR"})
            if rain > 10 and rng.random() < 0.5:
                rows_i.append({"timestamp": ts, "zone_id": z, "incident_type": "X",
                               "severity": "LOW", "status": "ACTIVE"})
    return (pd.DataFrame(rows_t), pd.DataFrame(rows_w), pd.DataFrame(rows_i))


def test_rain_speed_correlation_is_negative() -> None:
    t, w, _ = _frames()
    res = rain_vs_speed(t, w)
    assert res["correlation"] < -0.7
    assert res["points"]


def test_incidents_by_condition_counts() -> None:
    t, w, i = _frames()
    out = {r["condition"]: r["incidents"] for r in incidents_by_condition(w, i)}
    assert out.get("RAIN", 0) > out.get("CLEAR", 0)


def test_congestion_by_hour_shape() -> None:
    t, _, _ = _frames(1)
    out = congestion_by_hour(t)
    assert len(out) == 24
    assert all("hour" in r and "congestion" in r for r in out)


def test_pearson_guards() -> None:
    df = pd.DataFrame({"a": [1, 1, 1], "b": [1, 2, 3]})
    assert pearson(df, "a", "b") == 0.0
