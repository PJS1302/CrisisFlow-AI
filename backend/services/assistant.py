"""AI assistant (Phase 19) — grounded Q&A over the live snapshot.

Rule/intent based by default so answers NEVER fabricate numbers: every figure
is read from the orchestrator snapshot (which comes from simulators, models
and the risk engine). If OPENAI_API_KEY is set, the same structured context is
passed to an LLM with a strict "use only this data" system prompt (ADR-011).
"""

from __future__ import annotations

import re
from typing import Any

from backend.core.constants import ZONE_BY_ID

SYSTEM_RULES = (
    "You are CrisisFlow AI's assistant. You are given LIVE structured data. "
    "Use ONLY numbers present in the data. Never invent statistics. If the "
    "data does not contain the answer, say so. Max 120 words."
)


def _detect_zone(question: str) -> str | None:
    q = question.upper()
    for zid, meta in ZONE_BY_ID.items():
        if re.search(rf"\bZONE\s*{zid}\b", q) or meta["name"].upper() in q:
            return zid
    return None


def _parse_pct(question: str) -> int | None:
    m = re.search(r"(\d+)\s*%", question)
    return int(m.group(1)) if m else None


def build_context(snapshot: dict, zone_id: str | None) -> dict:
    zones = snapshot["zones"]
    if zone_id:
        zones = [z for z in zones if z["zone_id"] == zone_id]
    return {"sim_time": snapshot["sim_time"],
            "zones": zones,
            "hospitals": snapshot["hospitals"],
            "ambulances_available": [a for a in snapshot["ambulances"]
                                     if a["status"] == "AVAILABLE"],
            "active_incidents": snapshot["incidents"],
            "anomalies": snapshot["anomalies"],
            "latest_recommendations": snapshot["recommendations"][:5],
            "allocation": snapshot["allocation"]}


def answer(question: str, snapshot: dict,
           whatif_fn=None) -> dict[str, Any]:
    zone_id = _detect_zone(question)
    ctx = build_context(snapshot, zone_id)
    q = question.lower()

    if ("what if" in q or "what happens if" in q) and whatif_fn:
        pct = _parse_pct(question) or 30
        kind = ("rain" if "rain" in q else "traffic" if "traffic" in q
                else "demand" if ("emergency" in q or "demand" in q) else "rain")
        kwargs = {"rain_pct": pct, "zone_id": zone_id} if kind == "rain" else \
            {"traffic_pct": pct, "zone_id": zone_id} if kind == "traffic" else \
            {"demand_pct": pct, "zone_id": zone_id}
        res = whatif_fn(**kwargs)
        z = zone_id or next(iter(res["before"]))
        b, a = res["before"][z], res["after"][z]
        text = (f"If {kind} changes by {pct}% in Zone {z}: risk goes from "
                f"{b['risk']:.0f} ({b['level']}) to {a['risk']:.0f} ({a['level']}); "
                f"30-min congestion probability {b['congestion_probability']:.0%} → "
                f"{a['congestion_probability']:.0%}; predicted emergency requests "
                f"{b['demand_next_30m']:.1f} → {a['demand_next_30m']:.1f}.")
        if res["recommendations_after"]:
            text += f" Top action: {res['recommendations_after'][0]['action']}."
        return {"question": question, "answer": text, "grounded_in": ["what-if models", "risk engine"]}

    if ("why" in q) and any(k in q for k in ("critical", "risk", "high")) and zone_id:
        z = next(z for z in snapshot["zones"] if z["zone_id"] == zone_id)
        contrib = z["risk"]["contributions"]
        top = sorted(contrib.items(), key=lambda kv: -kv[1])[:3]
        text = (f"Zone {zone_id} risk is {z['risk']['overall']:.0f} "
                f"({z['risk']['level']}). Biggest contributions: "
                + ", ".join(f"{k} +{v}" for k, v in top)
                + f". Current congestion {z['congestion']:.0%}, avg speed "
                f"{z['speed']} km/h, rainfall {z['rainfall']} mm/h, "
                f"{z['requests_30m']} emergency requests in 30 min, "
                f"{z['active_incidents']} active incidents.")
        if z["predictions"].get("congestion"):
            text += (f" 15-30 min congestion probability: "
                     f"{z['predictions']['congestion']['probability']:.0%}.")
        return {"question": question, "answer": text,
                "grounded_in": [f"zone {zone_id} risk breakdown"]}

    if "congestion" in q or "traffic" in q:
        z = next((z for z in snapshot["zones"] if z["zone_id"] == zone_id), None)
        zones = [z] if z else snapshot["zones"]
        worst = max(zones, key=lambda x: x["predictions"].get(
            "congestion", {}).get("probability", 0))
        p = worst["predictions"].get("congestion", {})
        factors = ", ".join(f["feature"] for f in p.get("top_factors", [])[:3])
        text = (f"Highest congestion risk: Zone {worst['zone_id']} at "
                f"{p.get('probability', 0):.0%} (15-30 min). Current speed "
                f"{worst['speed']} km/h, congestion {worst['congestion']:.0%}, "
                f"condition {worst['condition']}, rainfall {worst['rainfall']} mm/h. "
                f"Top factors: {factors or 'n/a'}.")
        return {"question": question, "answer": text,
                "grounded_in": ["congestion model prediction"]}

    if "ambulance" in q or "deploy" in q:
        alloc = snapshot.get("allocation")
        avail = ctx["ambulances_available"]
        if alloc and alloc.get("assignments"):
            a = alloc["assignments"][0]
            text = (f"Optimizer ({alloc['solver']}) says: deploy "
                    f"{a['ambulance_code']} to Zone {a.get('zone_id')} for a "
                    f"{a['severity']} emergency, ETA {a['eta_minutes']} min, "
                    f"transport to {a.get('hospital_name', 'n/a')} "
                    f"({a.get('hospital_eta_minutes', 'n/a')} min). "
                    f"{len(avail)} ambulances still available.")
        else:
            text = (f"No active allocation this cycle. {len(avail)} ambulances "
                    f"available: " + (", ".join(a["code"] for a in avail[:6]) or "none") + ".")
        return {"question": question, "answer": text,
                "grounded_in": ["OR-Tools allocation", "live fleet status"]}

    # default: grounded overview
    k = snapshot["kpis"]
    worst = max(snapshot["zones"], key=lambda z: z["risk"]["overall"])
    text = (f"City status at sim time {snapshot['sim_time'][:16]}: overall risk "
            f"{k['overall_risk']:.0f} ({k['overall_level']}); worst zone "
            f"{worst['zone_id']} at {worst['risk']['overall']:.0f}. Avg 30-min "
            f"congestion probability {k['avg_congestion_prediction']:.0%}; "
            f"predicted emergency demand next 30 min {k['demand_next_30m_city']:.0f}; "
            f"avg hospital emergency load {k['hospital_load_avg']:.0%}. "
            f"{len(snapshot['incidents'])} active incidents, "
            f"{len(snapshot['anomalies'])} anomalies detected.")
    return {"question": question, "answer": text, "grounded_in": ["live snapshot"]}


def llm_answer_available() -> bool:
    import os
    return bool(os.getenv("OPENAI_API_KEY"))
