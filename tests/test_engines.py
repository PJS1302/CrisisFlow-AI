"""Phases 10-12 gate: risk engine, optimizer, decision engine."""

from backend.decision_engine import engine as decision_engine
from backend.decision_engine.risk import (compute_zone_risk, load_weights,
                                          risk_level)


def _zone(**over):
    base = {"zone_id": "B", "congestion": 0.5, "speed": 30.0,
            "rainfall": 5.0, "condition": "RAIN", "requests_30m": 8,
            "predicted_demand_30m": 9.0, "occupancy_ratio": 0.6,
            "predicted_hospital_ratio": 0.62,
            "incidents": [{"severity": "HIGH", "blockage": 0.38}]}
    base.update(over)
    return base


def test_risk_is_monotonic_in_congestion() -> None:
    base_speed = 40.0
    low = compute_zone_risk(_zone(congestion=0.2, speed=38.0), base_speed, 5.0)
    high = compute_zone_risk(_zone(congestion=0.9, speed=12.0), base_speed, 5.0)
    assert high["overall"] > low["overall"] + 10


def test_risk_weights_are_configurable_and_transparent() -> None:
    z = _zone()
    default = compute_zone_risk(z, 40.0, 5.0)
    heavy_hospital = compute_zone_risk(z, 40.0, 5.0,
                                       weights={"traffic": 0.0, "weather": 0.0,
                                                "emergency": 0.0, "hospital": 1.0,
                                                "incident": 0.0})
    assert heavy_hospital["sub_risks"]["hospital"] == default["sub_risks"]["hospital"]
    assert heavy_hospital["contributions"]["hospital"] == round(
        100 * max(z["occupancy_ratio"], z["predicted_hospital_ratio"]) ** 1.2, 1)
    assert load_weights()["traffic"] > 0  # defaults load


def test_risk_levels() -> None:
    assert risk_level(10) == "LOW"
    assert risk_level(50) == "MODERATE"
    assert risk_level(70) == "HIGH"
    assert risk_level(90) == "CRITICAL"


def test_optimizer_assigns_all_when_resources_sufficient() -> None:
    from backend.optimization.allocator import allocate
    ems = [{"id": i, "zone_id": "B", "severity": "HIGH",
            "lat": 11.0 + i * 0.001, "lng": 76.95} for i in range(3)]
    ambs = [{"code": f"AMB-{j:02d}", "lat": 11.0 + j * 0.01, "lng": 76.96}
            for j in range(3)]
    hosps = [{"id": 1, "name": "H1", "lat": 11.01, "lng": 76.96,
              "free_emergency_capacity": 10}]
    res = allocate(ems, ambs, hosps)
    assert len(res.assignments) == 3 and not res.unassigned
    assert res.solver in ("ortools-cpsat", "scipy-hungarian")


def test_optimizer_marks_unassigned_when_no_ambulances() -> None:
    from backend.optimization.allocator import allocate
    ems = [{"id": 1, "zone_id": "B", "severity": "CRITICAL",
            "lat": 11.0, "lng": 76.95}]
    res = allocate(ems, [], [])
    assert not res.assignments and res.unassigned[0]["severity"] == "CRITICAL"


def test_optimizer_prioritises_critical_when_scarce() -> None:
    from backend.optimization.allocator import allocate
    ems = [{"id": 1, "zone_id": "A", "severity": "LOW", "lat": 11.0, "lng": 76.9},
           {"id": 2, "zone_id": "B", "severity": "CRITICAL", "lat": 11.05, "lng": 76.95}]
    ambs = [{"code": "AMB-01", "lat": 11.0, "lng": 76.9}]  # next to the LOW one!
    hosps = [{"id": 1, "name": "H1", "lat": 11.01, "lng": 76.96,
              "free_emergency_capacity": 5}]
    res = allocate(ems, ambs, hosps)
    assert len(res.assignments) == 1
    assert res.assignments[0]["emergency_id"] == 2  # CRITICAL wins over proximity
    assert res.unassigned[0]["emergency_id"] == 1


def test_hospital_capacity_respected() -> None:
    from backend.optimization.allocator import _pick_hospital
    em = {"id": 1, "lat": 11.0, "lng": 76.95}
    hosps = [
        {"id": 1, "name": "Near but full", "lat": 11.001, "lng": 76.951,
         "free_emergency_capacity": 0},
        {"id": 2, "name": "Far with space", "lat": 11.05, "lng": 76.99,
         "free_emergency_capacity": 4},
    ]
    best, _ = _pick_hospital(em, hosps, mult=1.0, skip=None)
    assert best["id"] == 2  # full hospital is skipped


def test_decision_engine_grounds_reasons_in_numbers() -> None:
    snapshot = {"predictions": {"B": {"congestion": {"probability": 0.91},
                                      "demand": {"value": 12.0}}},
                "hospitals": [{"name": "H1", "zone_id": "B",
                               "occupancy_ratio": 0.93, "predicted_ratio": 0.95}],
                "anomalies": [{"zone_id": "B", "type": "EMERGENCY_SPIKE",
                               "score": 0.8,
                               "reason": "27 requests vs expected ~8"}]}
    risks = {"B": compute_zone_risk(_zone(), 40.0, 5.0)}
    alloc = {"solver": "ortools-cpsat",
             "assignments": [{"emergency_id": 1, "zone_id": "B",
                              "severity": "CRITICAL", "ambulance_code": "AMB-03",
                              "eta_minutes": 8.0, "hospital_id": 1,
                              "hospital_name": "H1", "hospital_eta_minutes": 6.0,
                              "alternative_hospital": None}],
             "unassigned": []}
    recs = decision_engine.generate(snapshot, risks, snapshot["anomalies"], alloc)
    types = {r["recommendation_type"] for r in recs}
    assert "DEPLOY_AMBULANCE" in types
    deploy = next(r for r in recs if r["recommendation_type"] == "DEPLOY_AMBULANCE")
    assert "AMB-03" in deploy["action"] and "8.0 min" in deploy["reason"]
    assert "HOSPITAL_SURGE_ALERT" in types
    surge = next(r for r in recs if r["recommendation_type"] == "HOSPITAL_SURGE_ALERT")
    assert "93%" in surge["reason"]
    spike = next(r for r in recs if r["recommendation_type"] == "INVESTIGATE_ANOMALY")
    assert "27 requests" in spike["reason"]
