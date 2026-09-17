"""Decision engine (Phase 12) — converts predictions + anomalies + risk +
optimization output into actionable, GROUNDED recommendations.

Every reason string embeds the actual numbers that triggered the rule.
Recommendations are decision-support, not validated medical/scientific advice.
"""

from __future__ import annotations

from typing import Any

CONGESTION_ALERT = 0.70


def generate(snapshot: dict, risks: dict[str, dict],
             anomalies: list[dict], allocation: dict | None) -> list[dict]:
    recs: list[dict] = []

    # 1) optimizer-driven deployment
    if allocation:
        for a in allocation.get("assignments", []):
            recs.append({
                "zone_id": a.get("zone_id"),
                "recommendation_type": "DEPLOY_AMBULANCE",
                "priority": "CRITICAL" if a["severity"] == "CRITICAL"
                else "HIGH" if a["severity"] == "HIGH" else "MEDIUM",
                "action": f"Deploy {a['ambulance_code']} → Zone {a.get('zone_id')}",
                "reason": (f"{a['severity']} emergency in Zone {a.get('zone_id')}; "
                           f"ETA {a['eta_minutes']} min via optimizer "
                           f"({allocation.get('solver')})"),
                "expected_impact": (f"response in {a['eta_minutes']} min vs "
                                    f"{(a.get('alternative_hospital') or {}).get('eta_minutes', 'n/a')} min alternative"),
            })
        for u in allocation.get("unassigned", []):
            recs.append({
                "zone_id": u.get("zone_id"),
                "recommendation_type": "RESOURCE_SHORTAGE",
                "priority": "CRITICAL",
                "action": f"Request mutual-aid ambulance for Zone {u.get('zone_id')}",
                "reason": f"No available ambulance for {u['severity']} emergency",
                "expected_impact": "avoid uncovered emergency call",
            })

    # 2) predicted congestion + weather -> redirect
    for zone_id, pred in snapshot.get("predictions", {}).items():
        congestion_p = pred.get("congestion", {}).get("probability", 0)
        zrisk = risks.get(zone_id, {})
        if congestion_p >= CONGESTION_ALERT and \
                zrisk.get("sub_risks", {}).get("weather", 0) >= 0.4:
            recs.append({
                "zone_id": zone_id,
                "recommendation_type": "TRAFFIC_REDIRECT",
                "priority": "HIGH",
                "action": f"Redirect traffic: Zone {zone_id} primary corridor → alternate route",
                "reason": (f"congestion probability {congestion_p:.0%} in 15-30 min "
                           f"with weather risk {zrisk['sub_risks']['weather']:.2f}"),
                "expected_impact": "keep emergency corridor throughput",
            })

    # 3) hospital overload -> notify
    for h in snapshot.get("hospitals", []):
        if h.get("predicted_ratio", 0) >= 0.85 or h.get("occupancy_ratio", 0) >= 0.9:
            recs.append({
                "zone_id": h.get("zone_id"),
                "recommendation_type": "HOSPITAL_SURGE_ALERT",
                "priority": "HIGH",
                "action": f"Notify {h['name']} to prepare surge capacity",
                "reason": (f"emergency load {h['occupancy_ratio']:.0%} now, "
                           f"predicted {h.get('predicted_ratio', 0):.0%} in 45 min"),
                "expected_impact": "prevent diversion of critical patients",
            })

    # 4) anomalies -> investigate
    for an in anomalies:
        recs.append({
            "zone_id": an.get("zone_id"),
            "recommendation_type": "INVESTIGATE_ANOMALY",
            "priority": "HIGH" if an["score"] > 0.5 else "MEDIUM",
            "action": f"Investigate {an['type'].lower().replace('_', ' ')} signal",
            "reason": an["reason"],
            "expected_impact": "early situational awareness",
        })

    # 5) nothing else triggered -> monitor
    if not recs:
        worst = max(risks.values(), key=lambda r: r["overall"], default=None)
        recs.append({
            "zone_id": worst["zone_id"] if worst else None,
            "recommendation_type": "MONITOR",
            "priority": "LOW",
            "action": "Continue monitoring — no threshold breaches",
            "reason": (f"highest zone risk {worst['overall']:.0f} "
                       f"({worst['level']}) below action thresholds" if worst
                       else "system nominal"),
            "expected_impact": "baseline vigilance",
        })

    # CRITICAL overall zone risk is itself an action trigger
    for zone_id, r in risks.items():
        if r["overall"] >= 80:
            top = max(r["contributions"].items(), key=lambda kv: kv[1])
            recs.append({
                "zone_id": zone_id,
                "recommendation_type": "EMERGENCY_PROTOCOL",
                "priority": "CRITICAL",
                "action": f"Activate emergency protocol for Zone {zone_id}",
                "reason": (f"zone risk {r['overall']:.0f} (CRITICAL); largest "
                           f"contributor {top[0]} +{top[1]}"),
                "expected_impact": "coordinated multi-agency response",
            })

    # dedupe identical actions, keep highest-priority ordering
    seen_actions: set[str] = set()
    unique: list[dict] = []
    for rec in recs:
        key = f"{rec['recommendation_type']}|{rec['action']}"
        if key in seen_actions:
            continue
        seen_actions.add(key)
        unique.append(rec)

    order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    unique.sort(key=lambda r: order[r["priority"]])
    return unique[:12]
