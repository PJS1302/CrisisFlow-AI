"""Optimization engine (Phase 11) — Google OR-Tools CP-SAT ambulance
assignment, minimising severity-weighted expected response time.

Constraints: one ambulance per emergency, one emergency per ambulance,
CRITICAL emergencies must be served when any ambulance is available.
Hospital selection: cheapest feasible hospital by travel time with emergency
capacity respected; alternative (2nd best) always reported.

If OR-Tools is unavailable, falls back to SciPy's Hungarian algorithm with
the same objective (documented ADR-010). Same output shape either way.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from backend.simulator.ambulances import haversine_km

logger = logging.getLogger(__name__)

try:
    from ortools.sat.python import cp_model
    ORTOOLS_AVAILABLE = True
except Exception:  # pragma: no cover - depends on environment
    ORTOOLS_AVAILABLE = False

CITY_SPEED_KMH = 38.0
UNASSIGNED_PENALTY = 10_000


@dataclass
class AllocationResult:
    assignments: list[dict] = field(default_factory=list)
    unassigned: list[dict] = field(default_factory=list)
    solver: str = "ortools-cpsat"
    objective: float = 0.0


def _travel_min(state, lat1, lng1, lat2, lng2) -> float:
    km = haversine_km(lat1, lng1, lat2, lng2)
    return max(2.0, km / CITY_SPEED_KMH * 60.0)


def allocate(emergencies: list[dict], ambulances: list[dict],
             hospitals: list[dict], response_multiplier: float = 1.0,
             ) -> AllocationResult:
    """emergencies: [{id, severity, lat, lng}]
    ambulances: [{code, lat, lng}] (AVAILABLE only)
    hospitals: [{id, name, lat, lng, free_emergency_capacity}]
    """
    if not emergencies:
        return AllocationResult()

    sev_w = {"LOW": 1.0, "MEDIUM": 1.6, "HIGH": 2.4, "CRITICAL": 3.5}
    n_e, n_a = len(emergencies), len(ambulances)

    # cost matrix: severity-weighted ETA in tenths of a minute (int for CP-SAT)
    cost = np.zeros((n_e, n_a), dtype=int)
    for i, em in enumerate(emergencies):
        for j, amb in enumerate(ambulances):
            eta = _travel_min(None, amb["lat"], amb["lng"], em["lat"], em["lng"]) \
                * response_multiplier
            cost[i, j] = int(eta * 10 * sev_w.get(em["severity"], 1.0))

    x = None
    if ORTOOLS_AVAILABLE and n_e and n_a:
        model = cp_model.CpModel()
        x = [[model.NewBoolVar(f"x_{i}_{j}") for j in range(n_a)] for i in range(n_e)]
        for i in range(n_e):
            model.Add(sum(x[i]) <= 1)
        for j in range(n_a):
            model.Add(sum(x[:, j] if False else [x[i][j] for i in range(n_e)]) <= 1)
        # CRITICAL emergencies must be served when any ambulance exists
        for i, em in enumerate(emergencies):
            if em["severity"] == "CRITICAL":
                model.Add(sum(x[i]) == 1)
        objective = [cost[i][j] * x[i][j] for i in range(n_e) for j in range(n_a)]
        unassigned = [UNASSIGNED_PENALTY * (1 - sum(x[i])) for i in range(n_e)]
        model.Minimize(sum(objective) + sum(unassigned))
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 3.0
        status = solver.Solve(model)
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            x = None
        else:
            chosen = [(i, j) for i in range(n_e) for j in range(n_a)
                      if solver.Value(x[i][j])]
            return _build_result(chosen, emergencies, ambulances, hospitals,
                                 cost, response_multiplier, "ortools-cpsat")

    # Fallback: Hungarian algorithm (scipy)
    return _hungarian(cost, emergencies, ambulances, hospitals,
                      response_multiplier)


def _hungarian(cost, emergencies, ambulances, hospitals,
               mult) -> AllocationResult:
    from scipy.optimize import linear_sum_assignment
    big = cost.max() * 10 + 1000 if cost.size else 1000
    padded = np.full((max(len(emergencies), len(ambulances)),) * 2, big, dtype=int)
    padded[:cost.shape[0], :cost.shape[1]] = cost
    rows, cols = linear_sum_assignment(padded)
    chosen = [(i, j) for i, j in zip(rows, cols)
              if i < len(emergencies) and j < len(ambulances)
              and cost[i, j] < big]
    return _build_result(chosen, emergencies, ambulances, hospitals,
                         cost, mult, "scipy-hungarian")


def _build_result(chosen, emergencies, ambulances, hospitals, cost, mult,
                  solver_name) -> AllocationResult:
    assignments, unassigned = [], []
    used = set()
    for i, em in enumerate(emergencies):
        match = [(i, j) for (ii, j) in chosen if ii == i]
        if not match:
            unassigned.append({"emergency_id": em["id"], "zone_id": em.get("zone_id"),
                               "severity": em["severity"],
                               "reason": "no ambulance available"})
            continue
        j = match[0][1]
        used.add(j)
        amb = ambulances[j]
        eta = cost[i][j] / 10 / {"LOW": 1.0, "MEDIUM": 1.6, "HIGH": 2.4,
                                 "CRITICAL": 3.5}[em["severity"]]
        hosp, alt_hosp = _pick_hospital(em, hospitals, mult, skip=None)
        assignments.append({
            "emergency_id": em["id"], "zone_id": em.get("zone_id"),
            "severity": em["severity"], "ambulance_code": amb["code"],
            "eta_minutes": round(float(eta), 1),
            "hospital_id": hosp["id"] if hosp else None,
            "hospital_name": hosp["name"] if hosp else None,
            "hospital_eta_minutes": round(hosp["eta"], 1) if hosp else None,
            "alternative_hospital": ({"name": alt_hosp["name"],
                                      "eta_minutes": round(alt_hosp["eta"], 1)}
                                     if alt_hosp else None),
        })
    _ = used
    return AllocationResult(assignments=assignments, unassigned=unassigned,
                            solver=solver_name)


def _pick_hospital(em, hospitals, mult, skip=None):
    cands = []
    for h in hospitals:
        if h["id"] == skip or h.get("free_emergency_capacity", 1) <= 0:
            continue
        eta = _travel_min(None, em["lat"], em["lng"], h["lat"], h["lng"]) * mult
        cands.append({"id": h["id"], "name": h["name"], "eta": eta})
    cands.sort(key=lambda c: c["eta"])
    if not cands:
        return None, None
    return cands[0], (cands[1] if len(cands) > 1 else None)
