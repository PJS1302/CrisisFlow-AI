"""Shared domain constants: the demo city (modeled on Coimbatore), hospitals,
ambulance fleet, corridors, and risk configuration defaults.

Documented decision (docs/decisions.md ADR-009): the simulation models six
city zones with realistic geography so demos are tangible. All identities are
approximations for simulation purposes only.
"""

from __future__ import annotations

ZONES: list[dict] = [
    {"zone_id": "A", "name": "Gandhipuram", "lat": 11.0183, "lng": 76.9674,
     "profile": "commercial", "base_speed": 42.0, "base_volume": 540},
    {"zone_id": "B", "name": "RS Puram", "lat": 11.0022, "lng": 76.9526,
     "profile": "mixed", "base_speed": 38.0, "base_volume": 480},
    {"zone_id": "C", "name": "Peelamedu", "lat": 11.0296, "lng": 77.0359,
     "profile": "corridor", "base_speed": 50.0, "base_volume": 610},
    {"zone_id": "D", "name": "Singanallur", "lat": 10.9925, "lng": 77.0273,
     "profile": "industrial", "base_speed": 44.0, "base_volume": 430},
    {"zone_id": "E", "name": "Ukkadam", "lat": 10.9905, "lng": 76.9551,
     "profile": "residential", "base_speed": 40.0, "base_volume": 360},
    {"zone_id": "F", "name": "Saibaba Colony", "lat": 11.0268, "lng": 76.9432,
     "profile": "residential", "base_speed": 41.0, "base_volume": 340},
]

ZONE_BY_ID = {z["zone_id"]: z for z in ZONES}

# Primary + alternate corridors used by traffic-redirect recommendations.
CORRIDORS: dict[str, tuple[str, str]] = {
    "A": ("Metupalayam Road", "Perur Bypass route"),
    "B": ("Trichy Road", "Ukkadam Bypass route"),
    "C": ("Avinashi Road", "Kalapatti Road"),
    "D": ("100 Feet Road", "Trichy Road service lane"),
    "E": ("Ukkadam Bypass", "Pollachi Road"),
    "F": ("West Boulevard", "Saravanampatti route"),
}

HOSPITALS: list[dict] = [
    {"id": 1, "name": "Coimbatore Medical College Hospital", "zone_id": "A",
     "lat": 11.0045, "lng": 76.9670, "total_beds": 800, "occupied_beds": 512,
     "emergency_capacity": 60, "emergency_occupancy": 24},
    {"id": 2, "name": "KMCH Hospital", "zone_id": "C",
     "lat": 11.0329, "lng": 77.0256, "total_beds": 1000, "occupied_beds": 655,
     "emergency_capacity": 70, "emergency_occupancy": 30},
    {"id": 3, "name": "PSG Hospitals", "zone_id": "C",
     "lat": 11.0185, "lng": 77.0193, "total_beds": 900, "occupied_beds": 560,
     "emergency_capacity": 55, "emergency_occupancy": 22},
    {"id": 4, "name": "KG Hospital", "zone_id": "F",
     "lat": 11.0163, "lng": 76.9558, "total_beds": 500, "occupied_beds": 300,
     "emergency_capacity": 45, "emergency_occupancy": 18},
    {"id": 5, "name": "Singanallur Government Hospital", "zone_id": "D",
     "lat": 10.9940, "lng": 77.0290, "total_beds": 350, "occupied_beds": 195,
     "emergency_capacity": 35, "emergency_occupancy": 12},
]

AMBULANCE_FLEET: list[dict] = [
    {"code": "AMB-01", "zone_id": "A"}, {"code": "AMB-02", "zone_id": "A"},
    {"code": "AMB-03", "zone_id": "B"}, {"code": "AMB-04", "zone_id": "B"},
    {"code": "AMB-05", "zone_id": "C"}, {"code": "AMB-06", "zone_id": "C"},
    {"code": "AMB-07", "zone_id": "D"}, {"code": "AMB-08", "zone_id": "D"},
    {"code": "AMB-09", "zone_id": "E"},
    {"code": "AMB-10", "zone_id": "F"},
]

SEVERITY_LEVELS = ("LOW", "MEDIUM", "HIGH", "CRITICAL")
SEVERITY_WEIGHTS = {"LOW": 1.0, "MEDIUM": 1.6, "HIGH": 2.4, "CRITICAL": 3.5}

WEATHER_CONDITIONS = ("CLEAR", "CLOUDY", "RAIN", "HEAVY_RAIN", "STORM", "FOG")

INCIDENT_TYPES = ("MINOR_ACCIDENT", "MAJOR_ACCIDENT", "BREAKDOWN",
                  "ROAD_CLOSURE", "FIRE")
EMERGENCY_TYPES = ("MEDICAL", "TRAUMA", "FIRE", "CRIME")

# Transparent, configurable risk-engine weights (Phase 10).
DEFAULT_RISK_WEIGHTS: dict[str, float] = {
    "traffic": 0.25, "weather": 0.15, "emergency": 0.25,
    "hospital": 0.15, "incident": 0.20,
}
RISK_LEVELS = ((40.0, "LOW"), (60.0, "MODERATE"), (80.0, "HIGH"), (101.0, "CRITICAL"))


def risk_level(score: float) -> str:
    for threshold, level in RISK_LEVELS:
        if score < threshold:
            return level
    return "CRITICAL"
