"""Phase 4 gate: ingestion pipeline handles dirty data end-to-end."""

import pandas as pd
import pytest

from backend.database.models import TrafficData
from backend.database.session import SessionLocal, engine
from backend.services.ingestion import clean, persist


def _dirty_traffic() -> pd.DataFrame:
    ts = pd.date_range("2026-09-14T08:00:00Z", periods=6, freq="5min")
    return pd.DataFrame([
        {"timestamp": ts[0], "zone_id": "A", "vehicle_count": 500,
         "average_speed": 40.0, "congestion_level": 0.3},
        {"timestamp": ts[0], "zone_id": "A", "vehicle_count": 500,   # duplicate
         "average_speed": 40.0, "congestion_level": 0.3},
        {"timestamp": ts[1], "zone_id": "A", "vehicle_count": None,  # missing
         "average_speed": float("nan"), "congestion_level": 0.35},
        {"timestamp": ts[2], "zone_id": "A", "vehicle_count": 99999,  # outlier
         "average_speed": 38.0, "congestion_level": 0.4},
        {"timestamp": "not-a-date", "zone_id": "A", "vehicle_count": 100,  # bad ts
         "average_speed": 30.0, "congestion_level": 0.5},
        {"timestamp": ts[3], "zone_id": "A", "vehicle_count": 520,
         "average_speed": 36.0, "congestion_level": 0.45},
    ])


def test_clean_reports_and_fixes_all_dirt_classes() -> None:
    cleaned, report = clean(_dirty_traffic(), "traffic_data")
    assert report["rows_in"] == 6
    assert report["invalid_timestamps"] == 1
    assert report["duplicates_removed"] == 1
    assert report["outliers_clipped"] >= 1
    assert report["rows_out"] == 4
    assert cleaned["vehicle_count"].isna().sum() == 0
    assert cleaned["vehicle_count"].max() <= 5000
    assert cleaned["timestamp"].dt.tz is not None  # normalised to UTC


def test_clean_empty_frame_is_safe() -> None:
    cleaned, report = clean(pd.DataFrame(), "traffic_data")
    assert report["rows_out"] == 0 and cleaned.empty


def test_persist_writes_rows() -> None:
    from backend.database.base import Base
    Base.metadata.create_all(bind=engine)
    cleaned, _ = clean(_dirty_traffic(), "traffic_data")
    with SessionLocal() as db:
        before = db.query(TrafficData).count()
        n = persist(db, cleaned, "traffic_data")
        db.commit()
        assert n == 4
        assert db.query(TrafficData).count() == before + 4
