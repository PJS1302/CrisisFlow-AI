# CrisisFlow AI 🚨

> **Real-Time Data & AI Decision Intelligence Platform**
> Ingests simulated/live city data → detects anomalies → predicts emerging
> risks → optimizes emergency-resource allocation → drives a real-time
> command-center dashboard.

**Data → Analysis → Detection → Prediction → Optimization → Decision → Real-Time Monitoring**

> ⚠️ **Disclaimer:** CrisisFlow AI is a *decision-support prototype*. Risk
> scores and recommendations are heuristic and **not** scientifically or
> medically validated.

---

## Status — phased build (verification gate at every phase)

| Phase | Deliverable | Status |
|---|---|---|
| 1 | Architecture + repository setup | ✅ **DONE & VERIFIED** |
| 2 | PostgreSQL + database models | ⬜ |
| 3 | Data simulators (correlated) | ⬜ |
| 4 | Data ingestion pipeline | ⬜ |
| 5 | EDA + analytics | ⬜ |
| 6-9 | ML: congestion, emergency demand, hospital load, anomalies | ⬜ |
| 10-12 | Risk engine, OR-Tools optimization, decision engine | ⬜ |
| 13-14 | FastAPI REST + WebSockets | ⬜ |
| 15-17 | React dashboard, live map, what-if simulator | ⬜ |
| 18-19 | Explainable AI (SHAP), grounded LLM assistant | ⬜ |
| 20 | Testing + Docker + documentation | ⬜ |

Full checklist with exit criteria: [`docs/phases.md`](docs/phases.md) ·
Architecture: [`docs/architecture.md`](docs/architecture.md) ·
Decision log: [`docs/decisions.md`](docs/decisions.md)

---

## Quickstart

### Option A — full stack with Docker (recommended demo path)

```bash
cp .env.example .env
docker compose up --build
```

| Service | URL |
|---|---|
| Command center (React) | http://localhost:5173 |
| Backend API docs (FastAPI) | http://localhost:8000/docs |
| Health probe | http://localhost:8000/api/v1/health |
| PostgreSQL | localhost:5432 (crisisflow/crisisflow) |
| Redis | localhost:6379 |

### Option B — local dev without Docker (zero-setup, SQLite)

```bash
cp .env.example .env                      # defaults to sqlite:///./crisisflow.db
python3 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt -r backend/requirements-dev.txt

python scripts/verify_setup.py            # Phase 1 verification gate
pytest                                    # backend test suite

uvicorn backend.main:app --reload --port 8000   # terminal 1 — API
cd frontend && npm install && npm run dev       # terminal 2 — UI on :5173
```

> **Note:** in ephemeral/sandboxed environments, reinstall dependencies per
> session (`pip install ... && npm install`); the repo itself is all that
> needs to persist.

---

## Repository map (what every file is for)

```
crisisflow-ai/
│
├── README.md                  ← this file: overview, quickstart, status
├── .env.example               ← template of every environment variable (no secrets)
├── .gitignore                 ← keeps .env, venvs, node_modules, *.db, ML artifacts out of git
├── .dockerignore              ← slims Docker build context
├── docker-compose.yml         ← full stack: postgres + redis + backend + frontend
├── Makefile                   ← make install | verify | test | dev-backend | dev-frontend | up | down
├── pytest.ini                 ← test discovery rooted at tests/ with repo imports
│
├── backend/                   ← Python package (import as `backend.*`)
│   ├── __init__.py            ← package docstring + __version__ (single source of truth)
│   ├── main.py                ← FastAPI app factory: CORS, routers, lifespan, / and /docs
│   ├── requirements.txt       ← runtime deps (minimal in Phase 1; grows per phase)
│   ├── requirements-dev.txt   ← pytest, httpx, ruff
│   ├── Dockerfile             ← python:3.11-slim + uvicorn (used by docker compose)
│   │
│   ├── core/
│   │   ├── config.py          ← pydantic-settings Settings (env-driven, cached)
│   │   └── logging.py         ← idempotent console logging setup
│   │
│   ├── api/
│   │   └── v1/
│   │       ├── __init__.py    ← v1 router aggregator (Phase 13 expands this)
│   │       └── health.py      ← GET /api/v1/health: app + database probe
│   │
│   ├── database/
│   │   ├── base.py            ← SQLAlchemy DeclarativeBase (all Phase-2 models inherit)
│   │   └── session.py         ← engine + SessionLocal + get_db dependency + health probe
│   │
│   ├── models/                ← (Phase 2) 8 ORM tables: traffic, weather, emergencies,
│   │                             hospitals, ambulances, incidents, predictions, recommendations
│   ├── simulator/             ← (Phase 3) 5 correlated simulators + scenario engine
│   ├── services/              ← (Phase 4) ingestion: validate → clean → persist → aggregate
│   ├── analytics/             ← (Phase 5) Pandas/NumPy analytics powering /analytics
│   ├── ml/                    ← (Phases 6-9, 18) forecasting + anomaly detection + SHAP
│   ├── optimization/          ← (Phase 11) OR-Tools ambulance/hospital allocation
│   └── decision_engine/       ← (Phases 10, 12) transparent risk score + recommendations
│
├── frontend/                  ← React + TypeScript command center
│   ├── package.json           ← deps: react 18; dev: vite 5, tailwind 3, typescript 5.6
│   ├── vite.config.ts         ← binds 0.0.0.0:5173, proxies /api + /ws to backend:8000
│   ├── tsconfig.json          ← strict TS config (noEmit; vite handles the build)
│   ├── index.html             ← SPA entry point
│   ├── vite-env.d.ts          ← vite client types (src/)
│   ├── tailwind.config.js     ← command-center theme incl. crisis severity colors
│   ├── postcss.config.js      ← tailwind + autoprefixer pipeline
│   ├── src/main.tsx           ← React root
│   ├── src/App.tsx            ← Phase-1 placeholder page (replaced in Phase 15)
│   ├── src/index.css          ← Tailwind directives + dark base styles
│   ├── Dockerfile             ← node build stage → nginx:alpine serving dist/
│   └── nginx.conf             ← SPA fallback + reverse proxy /api and /ws → backend
│
├── notebooks/                 ← (Phase 5) exploratory_analysis.ipynb
├── datasets/                  ← exported simulator snapshots for EDA
├── models/                    ← trained ML artifacts (gitignored; reproducible from code)
├── docs/
│   ├── architecture.md        ← system diagram, data flow, schema contract
│   ├── phases.md              ← 20-phase plan with exit criteria
│   └── decisions.md           ← ADRs: every assumption, documented
├── scripts/
│   └── verify_setup.py        ← Phase-1 gate: deps, config, DB, routes, structure
└── tests/
    ├── conftest.py            ← forces in-memory SQLite + test env for isolation
    ├── test_health.py         ← / and /api/v1/health + OpenAPI generation
    ├── test_config.py         ← settings defaults, CORS parsing, driver detection
    └── test_structure.py      ← repo scaffold matches the Phase-1 specification
```

---

## Tech stack

| Layer | Tools |
|---|---|
| Backend | Python 3.11+, FastAPI, WebSockets, Pydantic v2, SQLAlchemy 2 |
| Storage | PostgreSQL 16, Redis 7 (SQLite for zero-setup dev — ADR-001) |
| Data/ML | Pandas, NumPy, scikit-learn, XGBoost, statsmodels, SHAP *(later phases)* |
| Optimization | Google OR-Tools *(Phase 11)* |
| Frontend | React 18, TypeScript, Vite 5, Tailwind CSS 3, Recharts/Plotly, Leaflet |
| Testing | pytest (+ httpx TestClient), React testing *(Phase 15)* |
| Deployment | Docker + Docker Compose |

---

## Verification (Phase 1 exit gate)

All three gates were executed and passed before this phase was accepted:

```text
$ python scripts/verify_setup.py
✅ PASS Python 3.13.14
✅ PASS import fastapi / uvicorn / sqlalchemy / pydantic_settings
✅ PASS config loads
✅ PASS database connect (sqlite)
✅ PASS FastAPI app builds
✅ PASS repo structure
RESULT: PHASE 1 VERIFIED ✅

$ pytest        → tests pass (health, config, structure)
$ cd frontend && npm run build   → tsc + vite production build succeeds
```

Re-run them any time: `make verify && make test`, and
`cd frontend && npm run build`.

---

## Documentation

- [`docs/architecture.md`](docs/architecture.md) — system design, data flow, schema contract, guardrails
- [`docs/phases.md`](docs/phases.md) — the 20-phase build plan with per-phase exit criteria
- [`docs/decisions.md`](docs/decisions.md) — ADRs (SQLite fallback, simulator-first, dependency policy, pinned versions, proxying, train/infer split)
- Live API docs — `http://localhost:8000/docs` once the backend is running

## Limitations (by design, for now)

- Data is simulated (correlated scenario engine) until real API connectors are added.
- Risk scores are transparent weighted heuristics — not validated instruments.
- The LLM assistant (Phase 19) is optional and strictly grounded in
  database/analytics outputs; it never invents statistics.
