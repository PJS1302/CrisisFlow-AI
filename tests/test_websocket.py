"""Phase 14 gate: WebSocket streams typed updates from the pipeline."""

import pytest
from fastapi.testclient import TestClient

from backend.main import app

VALID_TYPES = {"traffic_update", "weather_update", "emergency_update",
               "hospital_update", "risk_update", "prediction_update",
               "recommendation_update", "ping"}


def test_ws_receives_updates_after_cycle():
    with TestClient(app) as c:
        orch = c.app.state.orchestrator
        with c.websocket_connect("/ws") as ws:
            for _ in range(6):
                orch.cycle()
            got = set()
            for _ in range(10):
                msg = ws.receive_json()
                assert msg["type"] in VALID_TYPES
                got.add(msg["type"])
            assert got & {"traffic_update", "risk_update",
                          "prediction_update", "hospital_update"}
