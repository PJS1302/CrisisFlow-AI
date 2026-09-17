# CrisisFlow AI — Architecture Decision Records (ADRs)

Every assumption that shapes the build is recorded here. Rule #18 of the
project spec: *if a decision involves an assumption, document it.*

---

## ADR-001 — SQLite as zero-setup local default; PostgreSQL in Docker

**Context.** The spec requires PostgreSQL. But contributors (and sandboxed
environments) may not have a Postgres server available for quick local runs.

**Decision.** `DATABASE_URL` defaults to SQLite via `.env`. Docker Compose
injects the PostgreSQL URL in the full-stack deployment. All database code is
written against SQLAlchemy 2.0 so both drivers behave identically for the
features we use. Phase 2 exit criteria require the models to work on **both**
engines.

**Consequences.** SQLite is fine for single-writer dev/testing; PostgreSQL is
the real historical store (concurrency, window functions, indexes).

## ADR-002 — Simulator-first, paid APIs later

**Context.** Paid/live APIs (traffic, weather) would make the project
unrunnable anywhere without keys and budget.

**Decision.** Phases 3-4 use realistic, *correlated* Python simulators with
injectable scenarios. Real API connectors can later implement the same
ingestion interface without touching downstream code.

## ADR-003 — Dependencies added per phase

**Context.** Installing xgboost/ortools/shap before they are used slows setup
and obscures which phase needs what.

**Decision.** `backend/requirements.txt` is minimal in Phase 1 and grows per
phase (roadmap kept as comments at the bottom of the file).

## ADR-004 — Risk score is a transparent heuristic, not a validated measure

**Decision.** The Phase 10 risk engine uses an explicit, configurable weighted
combination of sub-risk scores. UI and docs label it as decision-support;
we never claim scientific/medical validity (spec rules #19-20).

## ADR-005 — Frontend pins (React 18, Tailwind 3, Vite 5)

**Decision.** Stable, widely documented majors: React 18.3, Tailwind 3.4
(classic PostCSS setup), Vite 5, TypeScript 5.6. Upgrades are explicit,
deliberate steps — never accidental during a build phase.

## ADR-006 — Frontend proxies backend calls

**Decision.** The browser never calls backend origins directly. Vite dev
server proxies `/api/*` and `/ws` to FastAPI; the production nginx image does
the same. This avoids CORS surprises and mirrors how the docker stack runs.

## ADR-007 — ML training separated from inference

**Decision.** Training scripts/notebooks write artifacts to `models/`; the
`backend/ml` package only loads artifacts for real-time inference (spec rule
#13).
