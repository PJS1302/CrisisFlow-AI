# CrisisFlow AI — Optimization Methodology (Phase 11)

## Problem
Given a set of open emergencies and available ambulances (plus hospitals for
transport), assign resources to **minimise severity-weighted expected
emergency response time** under availability, uniqueness and capacity
constraints.

## Formulation (CP-SAT)
- Variables: `x[i][j] ∈ {0,1}` — ambulance j serves emergency i.
- Objective: `min Σ cost[i][j]·x[i][j] + 10 000·Σ (1 − Σ_j x[i][j])`
  where `cost[i][j] = severity_weight_i × ETA_ij` (tenths of a minute).
- Constraints:
  - each ambulance serves ≤ 1 emergency;
  - each emergency is served ≤ 1 ambulance;
  - **CRITICAL emergencies must be served** whenever any ambulance exists.
- ETA: haversine distance ÷ 38 km/h × 60 × live response-time multiplier
  (congestion + weather) — road conditions enter the cost directly.
- Solver budget: 3 s; accepts OPTIMAL or FEASIBLE.

## Hospital selection
For each served emergency: cheapest-feasible hospital by travel time with
`emergency_capacity` respected (full hospitals are skipped); the second-best
is always reported as the documented alternative.

## Fallback (ADR-010)
If OR-Tools is unavailable, the same cost matrix is solved with SciPy's
Hungarian algorithm (`linear_sum_assignment`) on a padded square matrix.
The result object reports which solver ran (`solver: "ortools-cpsat" |
"scipy-hungarian"`).

## Tests (tests/test_engines.py)
- all-served when resources suffice;
- none-served + explicit `unassigned` reasons when the fleet is empty;
- CRITICAL prioritised over a nearer LOW-severity call;
- full hospitals skipped in favour of farther ones with capacity.

## How it drives the demo
Every orchestrator cycle: open emergencies × available ambulances →
allocation → ambulances dispatched with ETAs → decision engine emits
"Deploy AMB-xx → Zone Y, ETA n min" recommendations (grounded in the
optimizer output) → pushed over WebSocket.
