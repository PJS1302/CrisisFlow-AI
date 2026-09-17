# CrisisFlow AI — Architecture Decision Records (ADRs)

Every assumption that shapes the build is recorded here (spec rule #18).

## ADR-001 — SQLite as zero-setup local default; PostgreSQL in Docker
`DATABASE_URL` defaults to SQLite via `.env`; Docker Compose injects the
PostgreSQL URL. All database code is SQLAlchemy 2.0; both drivers behave
identically for the features used. Phase 2 exit required both engines.

## ADR-002 — Simulator-first, paid APIs later
Realistic *correlated* simulators with injectable scenarios; real API
connectors can later implement the same ingestion interface.

## ADR-003 — Dependencies added per phase
requirements.txt grew per phase (final list covers pandas/numpy/sklearn/
xgboost/shap/ortools/pyarrow).

## ADR-004 — Risk score is a transparent heuristic
Explicit configurable weighted combination; labelled decision-support
everywhere; never claimed as validated (spec rules #19-20).

## ADR-005 — Frontend pins (React 18, Tailwind 3, Vite 5, TS 5.6, react-leaflet 4)
Stable majors; react-leaflet pinned to 4.2.1 because v5 requires React 19.

## ADR-006 — Frontend proxies backend calls
Browser never calls backend origins directly: Vite dev proxy + nginx proxy
`/api/*` and `/ws`.

## ADR-007 — ML training separated from inference
Training lives in scripts/ + notebooks/ and writes artifacts to `models/`;
the backend only loads artifacts for inference. If artifacts are missing the
registry uses documented heuristic fallbacks so the platform still runs.

## ADR-008 — Added `hospital_status_log` table
The spec's 8 tables have no occupancy *history*, which the hospital-load
model and analytics require. An extension table records (timestamp,
hospital_id, occupied_beds, emergency_occupancy, capacities) each tick.

## ADR-009 — Demo city modelled on Coimbatore
Six zones (Gandhipuram, RS Puram, Peelamedu, Singanallur, Ukkadam,
Saibaba Colony) with approximate coordinates and plausible hospital
placements. Simulation fiction — not real facility data.

## ADR-010 — OR-Tools CP-SAT with SciPy Hungarian fallback
CP-SAT minimises severity-weighted response time (10 000-penalty per
unserved emergency; CRITICAL must be served when any ambulance exists).
If ortools is unavailable the SciPy Hungarian algorithm solves the same
objective with the same output contract (`solver` field reports which ran).

## ADR-011 — Model selection is honest, not accuracy-maximal
- Congestion: highest ROC-AUC among candidates with recall ≥ heuristic
  baseline; thresholds tuned for F1 on a held-out calibration slice.
- Demand/hospital: ML must beat the naive baseline by ≥5% RMSE, else the
  baseline is kept and *the report says so* (hospital: persistence won).
- metrics.json ships every candidate's metrics — nothing hidden.

## ADR-012 — Assistant is grounded-first
Deterministic rule engine composes answers exclusively from the live
snapshot. With `OPENAI_API_KEY` set, the same structured context is passed
to an LLM under a "use only this data, never invent statistics" system
prompt; without a key nothing degrades.

## ADR-013 — Trained artifacts committed for demo-readiness
`models/*.joblib` + `metrics.json` are committed (reproducible via
`scripts/generate_history.py` + `scripts/train_models.py`, seed pinned) so
`docker compose up` serves trained models immediately.
