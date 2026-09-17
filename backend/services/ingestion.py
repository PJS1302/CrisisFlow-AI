"""Data ingestion pipeline (Phase 4).

    raw rows -> schema validation -> cleaning -> PostgreSQL/SQLite -> analytics

Handles: missing values, duplicate events, invalid values, timestamp
normalisation, outliers. Returns a report of what was touched so tests (and
the UI) can prove data quality.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

import pandas as pd
from sqlalchemy.orm import Session

from backend.database.models import (Ambulance, EmergencyEvent, Hospital,
                                     HospitalStatusLog, Prediction,
                                     Recommendation, RoadIncident, TrafficData,
                                     WeatherData)

logger = logging.getLogger(__name__)

SCHEMAS: dict[str, dict] = {
    "traffic_data": {
        "columns": ["timestamp", "zone_id", "vehicle_count",
                    "average_speed", "congestion_level"],
        "numeric": {"vehicle_count": (0, 5000), "average_speed": (0, 120),
                    "congestion_level": (0, 1)},
        "keys": ["zone_id", "timestamp"],
    },
    "weather_data": {
        "columns": ["timestamp", "zone_id", "temperature", "rainfall",
                    "humidity", "wind_speed", "weather_condition"],
        "numeric": {"temperature": (-10, 60), "rainfall": (0, 80),
                    "humidity": (0, 100), "wind_speed": (0, 150)},
        "keys": ["zone_id", "timestamp"],
    },
    "hospital_status_log": {
        "columns": ["timestamp", "hospital_id", "occupied_beds",
                    "emergency_occupancy", "total_beds", "emergency_capacity"],
        "numeric": {"occupied_beds": (0, 5000), "emergency_occupancy": (0, 500),
                    "total_beds": (1, 5000), "emergency_capacity": (1, 500)},
        "keys": ["hospital_id", "timestamp"],
    },
}


def normalise_timestamps(df: pd.DataFrame) -> pd.DataFrame:
    """Coerce to timezone-aware UTC; drop rows that cannot be parsed."""
    df = df.copy()
    ts = pd.to_datetime(df["timestamp"], errors="coerce", utc=True)
    dropped = int(ts.isna().sum())
    df["timestamp"] = ts
    if dropped:
        df = df.dropna(subset=["timestamp"])
    return df


def remove_duplicates(df: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    before = len(df)
    df = df.drop_duplicates(subset=keys, keep="last").reset_index(drop=True)
    logger.debug("Dedup: removed %d rows", before - len(df))
    return df


def clip_outliers(df: pd.DataFrame, rules: dict[str, tuple[float, float]],
                  ) -> pd.DataFrame:
    """Domain-rule outliers are CLIPPED (not dropped) to preserve volume."""
    for col, (lo, hi) in rules.items():
        if col in df:
            df[col] = pd.to_numeric(df[col], errors="coerce").clip(lo, hi)
    return df


def fill_missing(df: pd.DataFrame, group_col: str) -> pd.DataFrame:
    """Small numeric gaps are interpolated within each series (limit=3)."""
    numeric = [c for c in df.columns
               if pd.api.types.is_numeric_dtype(df[c]) and c != group_col]
    df[numeric] = (df.groupby(group_col)[numeric]
                     .transform(lambda s: s.interpolate(limit=3)))
    return df


def clean(df: pd.DataFrame, schema_name: str) -> tuple[pd.DataFrame, dict]:
    """Full pipeline for one table. Returns (clean_df, report)."""
    schema = SCHEMAS[schema_name]
    report = {"schema": schema_name, "rows_in": len(df)}
    if df.empty:
        report.update(rows_out=0, duplicates_removed=0, outliers_clipped=0,
                      missing_filled=0, invalid_timestamps=0)
        return df, report

    before_ts = len(df)
    df = normalise_timestamps(df)
    invalid_ts = before_ts - len(df)

    before_dup = len(df)
    df = remove_duplicates(df, schema["keys"])
    dups = before_dup - len(df)

    clipped = 0
    numeric_cols = list(schema["numeric"].keys())
    for col, (lo, hi) in schema["numeric"].items():
        if col in df:
            vals = pd.to_numeric(df[col], errors="coerce")
            clipped += int(((vals < lo) | (vals > hi)).sum())
            df[col] = vals.clip(lo, hi)

    missing_before = int(df[numeric_cols].isna().sum().sum())
    df = fill_missing(df, schema["keys"][0])
    filled = missing_before - int(df[numeric_cols].isna().sum().sum())
    # anything still missing -> drop (can't trust it)
    df = df.dropna(subset=schema["columns"]).reset_index(drop=True)

    report.update(rows_out=len(df), duplicates_removed=int(dups),
                  outliers_clipped=clipped, missing_filled=int(filled),
                  invalid_timestamps=int(invalid_ts))
    return df, report


# -- persistence -------------------------------------------------------------

_MODEL_MAP = {
    "traffic_data": TrafficData, "weather_data": WeatherData,
    "hospital_status_log": HospitalStatusLog,
}


def persist(session: Session, df: pd.DataFrame, schema_name: str) -> int:
    """Bulk-insert cleaned rows. `external_id` maps to EmergencyEvent/RoadIncident ids."""
    if df.empty:
        return 0
    model = _MODEL_MAP[schema_name]
    records = df.to_dict(orient="records")
    for r in records:
        ts = r.get("timestamp")
        if isinstance(ts, pd.Timestamp):
            r["timestamp"] = ts.to_pydatetime()
        elif isinstance(ts, datetime) and ts.tzinfo is None:
            r["timestamp"] = ts.replace(tzinfo=timezone.utc)
    session.bulk_insert_mappings(model, records)  # type: ignore[arg-type]
    return len(records)


def persist_emergencies(session: Session, rows: list[dict]) -> int:
    for r in rows:
        session.add(EmergencyEvent(
            timestamp=r["timestamp"], zone_id=r["zone_id"],
            event_type=r["event_type"], severity=r["severity"],
            latitude=r["latitude"], longitude=r["longitude"], status=r["status"]))
    return len(rows)


def persist_incidents(session: Session, rows: list[dict]) -> int:
    for r in rows:
        session.add(RoadIncident(
            timestamp=r["timestamp"], zone_id=r["zone_id"],
            incident_type=r["incident_type"], severity=r["severity"],
            status=r["status"]))
    return len(rows)


def sync_current_state(session: Session, state) -> None:
    """Upsert current hospital + ambulance state (current-state tables)."""
    for h in state.hospitals:
        row = session.get(Hospital, h.id)
        if row:
            row.occupied_beds = h.occupied_beds
            row.emergency_occupancy = h.emergency_occupancy
    for a in state.ambulances:
        row = session.get(Ambulance, a.code)
        if row:
            row.status = a.status
            row.latitude = a.lat
            row.longitude = a.lng
            row.availability = 1 if a.status == "AVAILABLE" else 0
