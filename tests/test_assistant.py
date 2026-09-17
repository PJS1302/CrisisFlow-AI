"""Phase 19 gate: assistant answers are grounded in the provided snapshot."""

from backend.services import assistant


def _snapshot():
    return {
        "sim_time": "2026-09-14T10:30:00+00:00",
        "kpis": {"overall_risk": 62.0, "overall_level": "MODERATE",
                 "avg_congestion_prediction": 0.44,
                 "demand_next_30m_city": 18.0, "hospital_load_avg": 0.55},
        "zones": [{
            "zone_id": "B", "name": "RS Puram", "congestion": 0.72,
            "speed": 18.0, "condition": "HEAVY_RAIN", "rainfall": 14.0,
            "requests_30m": 27, "active_incidents": 1,
            "risk": {"overall": 87.0, "level": "CRITICAL",
                     "sub_risks": {"traffic": 0.8, "weather": 0.7,
                                   "emergency": 0.9, "hospital": 0.6,
                                   "incident": 0.5},
                     "contributions": {"traffic": 20.0, "weather": 10.5,
                                       "emergency": 22.5, "hospital": 9.0,
                                       "incident": 10.0}},
            "predictions": {"congestion": {"probability": 0.91,
                                           "top_factors": [
                                               {"feature": "rainfall",
                                                "contribution": 0.4}]},
                            "demand": {"value": 12.0}},
        }],
        "hospitals": [{"hospital_id": 1, "name": "H1", "zone_id": "B",
                       "occupancy_ratio": 0.6}],
        "ambulances": [{"code": "AMB-03", "zone_id": "B", "status": "EN_ROUTE",
                        "lat": 11.0, "lng": 76.95},
                       {"code": "AMB-05", "zone_id": "C", "status": "AVAILABLE",
                        "lat": 11.03, "lng": 77.03}],
        "incidents": [{"id": 1, "zone_id": "B", "type": "MAJOR_ACCIDENT",
                       "severity": "CRITICAL", "status": "ACTIVE",
                       "started_at": "2026-09-14T10:20:00+00:00"}],
        "anomalies": [{"zone_id": "B", "type": "EMERGENCY_SPIKE",
                       "observed": 27, "expected": 8.0, "score": 0.8,
                       "reason": "27 requests in 30 min vs expected ~8"}],
        "recommendations": [],
        "allocation": {"solver": "ortools-cpsat",
                       "assignments": [{"emergency_id": 1, "zone_id": "B",
                                        "severity": "CRITICAL",
                                        "ambulance_code": "AMB-03",
                                        "eta_minutes": 8.0, "hospital_id": 1,
                                        "hospital_name": "H1",
                                        "hospital_eta_minutes": 6.0,
                                        "alternative_hospital": None}],
                       "unassigned": []},
    }


def test_why_zone_critical_uses_real_numbers() -> None:
    res = assistant.answer("Why is Zone B critical?", _snapshot())
    assert "87" in res["answer"]          # risk score from snapshot
    assert "27" in res["answer"]          # requests from snapshot
    assert res["grounded_in"]


def test_congestion_question_cites_model_output() -> None:
    res = assistant.answer("What is causing the congestion in Zone B?", _snapshot())
    assert "91%" in res["answer"]
    assert "rainfall" in res["answer"].lower()


def test_ambulance_question_cites_optimizer() -> None:
    res = assistant.answer("Which ambulance should be deployed?", _snapshot())
    assert "AMB-03" in res["answer"] and "8.0 min" in res["answer"]


def test_whatif_question_runs_models() -> None:
    calls = {}

    def fake_whatif(**kw):
        calls.update(kw)
        z = kw.get("zone_id") or "A"
        return {"before": {z: {"risk": 62.0, "level": "MODERATE",
                               "congestion_probability": 0.5,
                               "demand_next_30m": 10.0}},
                "after": {z: {"risk": 86.0, "level": "HIGH",
                              "congestion_probability": 0.91,
                              "demand_next_30m": 14.0}},
                "recommendations_after": [{"action": "Deploy additional ambulance"}]}

    res = assistant.answer("What happens if rainfall increases by 30%?",
                           _snapshot(), whatif_fn=fake_whatif)
    assert "62" in res["answer"] and "86" in res["answer"]
    assert calls  # what-if was actually invoked, not invented
