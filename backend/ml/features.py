"""Feature engineering (Phases 6-8).

One source of truth: the SAME builders feed training (scripts/train_models.py)
and real-time inference (ModelRegistry), so live feature vectors always match
what the models were trained on.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

CONGESTION_FEATURES = [
    "vehicle_count", "average_speed", "congestion_lag1", "congestion_ma3",
    "rainfall", "humidity", "wind_speed", "incident_count_15m",
    "hour_sin", "hour_cos", "is_rush", "dow",
]

DEMAND_FEATURES = [
    "count_lag1", "count_lag2", "count_same_hour_yesterday", "count_ma3",
    "rainfall", "congestion", "incident_count", "hour_sin", "hour_cos",
    "is_rush", "is_weekend", "dow",
]

HOSPITAL_FEATURES = [
    "ratio_lag1", "ratio_ma2", "city_demand_30m", "city_demand_60m",
    "rainfall", "congestion", "hour_sin", "hour_cos", "dow",
]


def _time_features(df: pd.DataFrame) -> pd.DataFrame:
    hour = df["timestamp"].dt.hour + df["timestamp"].dt.minute / 60.0
    df["hour_sin"] = np.sin(2 * np.pi * hour / 24)
    df["hour_cos"] = np.cos(2 * np.pi * hour / 24)
    df["is_rush"] = ((df["timestamp"].dt.hour >= 8) & (df["timestamp"].dt.hour < 11)) | \
                    ((df["timestamp"].dt.hour >= 17) & (df["timestamp"].dt.hour < 21))
    df["is_rush"] = df["is_rush"].astype(int)
    df["dow"] = df["timestamp"].dt.dayofweek
    df["is_weekend"] = (df["dow"] >= 5).astype(int)
    return df


def build_congestion_dataset(traffic: pd.DataFrame, weather: pd.DataFrame,
                             incidents: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series, pd.Series]:
    """5-min grid per zone; label = congestion > 0.65 within t+15..30 min."""
    t = traffic.copy()
    t["timestamp"] = t["timestamp"].dt.floor("5min")
    g = t.groupby(["zone_id", "timestamp"]).agg(
        vehicle_count=("vehicle_count", "mean"),
        average_speed=("average_speed", "mean"),
        congestion=("congestion_level", "mean")).reset_index()

    w = weather.copy()
    w["timestamp"] = w["timestamp"].dt.floor("5min")
    w = w.groupby(["zone_id", "timestamp"]).agg(
        rainfall=("rainfall", "mean"), humidity=("humidity", "mean"),
        wind_speed=("wind_speed", "mean")).reset_index()
    g = g.merge(w, on=["zone_id", "timestamp"], how="left")

    if not incidents.empty:
        i = incidents.copy()
        i["timestamp"] = i["timestamp"].dt.floor("5min")
        icount = i.groupby(["zone_id", "timestamp"]).size().rename("incident_count_15m")
        g = g.merge(icount.reset_index(), on=["zone_id", "timestamp"], how="left")
    else:
        g["incident_count_15m"] = 0
    g[["rainfall", "humidity", "wind_speed", "incident_count_15m"]] = \
        g[["rainfall", "humidity", "wind_speed", "incident_count_15m"]].fillna(0)

    g = g.sort_values(["zone_id", "timestamp"])
    g = _time_features(g)
    g["congestion_lag1"] = g.groupby("zone_id")["congestion"].shift(1)
    g["congestion_ma3"] = g.groupby("zone_id")["congestion"].transform(
        lambda s: s.rolling(3, min_periods=1).mean().shift(1))

    # future max congestion in t+3..t+6 grid steps (15-30 min)
    def _futmax(s: pd.Series) -> pd.Series:
        arr = s.to_numpy()
        out = np.full(len(arr), np.nan)
        for i in range(len(arr) - 3):
            out[i] = arr[i + 3:min(i + 7, len(arr))].max()
        return pd.Series(out, index=s.index)

    g["future_max"] = g.groupby("zone_id")["congestion"].transform(_futmax)
    g = g.dropna(subset=["congestion_lag1", "congestion_ma3", "future_max"])
    X = g[CONGESTION_FEATURES].astype(float)
    y = (g["future_max"] > 0.60).astype(int)
    return X, y, g["timestamp"]


def build_demand_dataset(emergencies: pd.DataFrame, weather: pd.DataFrame,
                         traffic: pd.DataFrame, incidents: pd.DataFrame,
                         ) -> tuple[pd.DataFrame, pd.Series]:
    """30-min buckets per zone. Features from bucket t-1 predict count in t."""
    if emergencies.empty:
        return pd.DataFrame(), pd.Series(dtype=float)
    e = emergencies.copy()
    e["bucket"] = e["timestamp"].dt.floor("30min")
    counts = e.groupby(["zone_id", "bucket"]).size().rename("count").reset_index()

    # full grid so quiet hours exist
    grid = []
    for z in counts["zone_id"].unique():
        rng = pd.date_range(counts["bucket"].min(), counts["bucket"].max(), freq="30min")
        grid.append(pd.DataFrame({"zone_id": z, "bucket": rng}))
    counts = pd.concat(grid).merge(counts, on=["zone_id", "bucket"], how="left") \
        .fillna({"count": 0})

    w = weather.copy()
    w["bucket"] = w["timestamp"].dt.floor("30min")
    w = w.groupby(["zone_id", "bucket"]).agg(rainfall=("rainfall", "mean")).reset_index()

    t = traffic.copy()
    t["bucket"] = t["timestamp"].dt.floor("30min")
    t = t.groupby(["zone_id", "bucket"]).agg(congestion=("congestion_level", "mean")).reset_index()

    i = pd.DataFrame()
    if not incidents.empty:
        i = incidents.copy()
        i["bucket"] = i["timestamp"].dt.floor("30min")
        i = i.groupby(["zone_id", "bucket"]).size().rename("incident_count").reset_index()

    df = counts.merge(w, on=["zone_id", "bucket"], how="left") \
               .merge(t, on=["zone_id", "bucket"], how="left") \
               .merge(i, on=["zone_id", "bucket"], how="left")
    df[["rainfall", "congestion", "incident_count"]] = \
        df[["rainfall", "congestion", "incident_count"]].fillna(0)

    df = df.sort_values(["zone_id", "bucket"])
    df["count_lag1"] = df.groupby("zone_id")["count"].shift(1)
    df["count_lag2"] = df.groupby("zone_id")["count"].shift(2)
    lag48 = df.groupby("zone_id")["count"].shift(48)
    fallback = df.groupby("zone_id")["count"].transform(
        lambda s: s.rolling(8, min_periods=1).mean().shift(1))
    # true same-hour-yesterday lag when history allows; expanding-mean fallback
    # for short histories so the dataset is usable in tests / live warmup too
    df["count_same_hour_yesterday"] = lag48.fillna(fallback)
    df["count_ma3"] = df.groupby("zone_id")["count"].transform(
        lambda s: s.rolling(3, min_periods=1).mean().shift(1))
    df = _time_features(df.rename(columns={"bucket": "timestamp"}))
    df = df.dropna(subset=["count_lag1", "count_lag2", "count_ma3"])

    X = df[DEMAND_FEATURES].astype(float)
    y = df["count"].astype(float)
    return X, y


def build_hospital_dataset(hlog: pd.DataFrame, emergencies: pd.DataFrame,
                           weather: pd.DataFrame, traffic: pd.DataFrame,
                           ) -> tuple[pd.DataFrame, pd.Series]:
    """15-min grid per hospital. Label = mean emergency-load ratio t+30..60 min."""
    h = hlog.copy()
    h["timestamp"] = h["timestamp"].dt.floor("15min")
    h = h.groupby(["hospital_id", "timestamp"]).agg(
        emergency_occupancy=("emergency_occupancy", "mean"),
        emergency_capacity=("emergency_capacity", "mean")).reset_index()
    h["ratio"] = h["emergency_occupancy"] / h["emergency_capacity"].clip(lower=1)

    e = pd.DataFrame(columns=["timestamp", "n"])
    if not emergencies.empty:
        e = emergencies.copy()
        e["timestamp"] = e["timestamp"].dt.floor("15min")
        e = e.groupby("timestamp").size().rename("n").reset_index()

    def _demand_window(ts, minutes: int) -> float:
        if e.empty:
            return 0.0
        cutoff = ts - pd.Timedelta(minutes=minutes)
        return float(e[(e["timestamp"] > cutoff) & (e["timestamp"] <= ts)]["n"].sum())

    h = h.sort_values(["hospital_id", "timestamp"])
    h["ratio_lag1"] = h.groupby("hospital_id")["ratio"].shift(1)
    h["ratio_ma2"] = h.groupby("hospital_id")["ratio"].transform(
        lambda s: s.rolling(2, min_periods=1).mean().shift(1))

    h["city_demand_30m"] = h["timestamp"].apply(lambda ts: _demand_window(ts, 30))
    h["city_demand_60m"] = h["timestamp"].apply(lambda ts: _demand_window(ts, 60))

    w = weather.copy()
    w["timestamp"] = w["timestamp"].dt.floor("15min")
    w = w.groupby(["zone_id", "timestamp"]).agg(rainfall=("rainfall", "mean")).reset_index()
    t = traffic.copy()
    t["timestamp"] = t["timestamp"].dt.floor("15min")
    t = t.groupby(["zone_id", "timestamp"]).agg(congestion=("congestion_level", "mean")).reset_index()

    from backend.core.constants import HOSPITALS
    zmap = {x["id"]: x["zone_id"] for x in HOSPITALS}
    h["zone_id"] = h["hospital_id"].map(zmap)
    h = h.merge(w, on=["zone_id", "timestamp"], how="left") \
         .merge(t, on=["zone_id", "timestamp"], how="left")
    h[["rainfall", "congestion"]] = h[["rainfall", "congestion"]].fillna(0)

    h = _time_features(h)

    # label: mean ratio over t+2..t+4 steps (30-60 min)
    def _futmean(s: pd.Series) -> pd.Series:
        arr = s.to_numpy()
        out = np.full(len(arr), np.nan)
        for i in range(len(arr) - 2):
            out[i] = arr[i + 2:min(i + 5, len(arr))].mean()
        return pd.Series(out, index=s.index)

    h["future_ratio"] = h.groupby("hospital_id")["ratio"].transform(_futmean)
    h = h.dropna(subset=["ratio_lag1", "ratio_ma2", "future_ratio"])

    X = h[HOSPITAL_FEATURES].astype(float)
    y = h["future_ratio"].astype(float)
    return X, y
