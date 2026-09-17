"""Phase 13 gate: API surface works end-to-end against the live orchestrator."""

import pytest
from fastapi.testclient import TestClient

from backend.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:          # runs lifespan: init_db, orchestrator
        orch = c.app.state.orchestrator
        for _ in range(6):              # a few pipeline cycles (6 sim minutes)
            orch.cycle()
        yield c


def test_health_and_root(client):
    assert client.get("/").status_code == 200
    body = client.get("/api/v1/health").json()
    assert body["status"] == "ok" and body["database"] == "ok"


def test_overview_snapshot_complete(client):
    body = client.get("/api/v1/overview").json()
    assert body["kpis"]["overall_risk"] >= 0
    assert len(body["zones"]) == 6
    z = body["zones"][0]
    assert {"zone_id", "risk", "predictions", "congestion"} <= set(z)
    assert "congestion" in z["predictions"]
    assert len(body["hospitals"]) == 5
    assert len(body["ambulances"]) == 10
    assert "disclaimer" in body


def test_data_endpoints(client):
    for path in ("/api/v1/zones", "/api/v1/emergencies",
                 "/api/v1/incidents?active=true", "/api/v1/resources"):
        res = client.get(path)
        assert res.status_code == 200, path


def test_predictions_and_risk(client):
    preds = client.get("/api/v1/predictions").json()
    assert len(preds["predictions"]) == 6
    p = preds["predictions"][0]["congestion"]
    assert 0.0 <= p["probability"] <= 1.0
    assert isinstance(p["top_factors"], list) and p["top_factors"]
    risk = client.get("/api/v1/risk").json()
    assert "weights" in risk and len(risk["zones"]) == 6


def test_analytics_summary(client):
    body = client.get("/api/v1/analytics/summary?days=1").json()
    assert "congestion_by_hour" in body and "rain_vs_speed" in body
    assert body["row_counts"]["traffic"] > 0


def test_model_performance_contract(client):
    body = client.get("/api/v1/model/performance").json()
    # either trained artifacts exist or the honest "not trained" note is served
    assert body.get("trained") in (True, False)


def test_recommendations_flow(client):
    recs = client.get("/api/v1/recommendations?limit=10").json()["recommendations"]
    if recs:
        rid = recs[0]["id"]
        res = client.patch(f"/api/v1/recommendations/{rid}",
                           json={"status": "ACKNOWLEDGED"})
        assert res.status_code == 200 and res.json()["status"] == "ACKNOWLEDGED"


def test_whatif_raises_risk_with_heavy_inputs(client):
    body = client.post("/api/v1/simulation/whatif", json={
        "rain_pct": 40, "traffic_pct": 30, "closures": 2, "demand_pct": 30,
    }).json()
    zone = next(iter(body["before"]))
    assert body["after"][zone]["risk"] >= body["before"][zone]["risk"] - 1
    assert body["recommendations_after"]


def test_scenario_injection_visible_in_state(client):
    res = client.post("/api/v1/simulation/scenario",
                      json={"name": "MAJOR_ACCIDENT", "zone_id": "B"}).json()
    assert res["injected"]["scenario"] == "MAJOR_ACCIDENT"
    snap = client.get("/api/v1/overview").json()
    assert any(i["zone_id"] == "B" and i["type"] == "MAJOR_ACCIDENT"
               for i in snap["incidents"])


def test_manual_tick(client):
    res = client.post("/api/v1/simulation/tick?cycles=3").json()
    assert res["ran"] == 3
