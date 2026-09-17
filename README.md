# CrisisFlow AI 🚨

> **Real-Time Data & AI Decision Intelligence Platform**
> Monitors a simulated city → detects anomalies → predicts emerging risks →
> optimizes emergency resources with OR-Tools → drives a live command-center
> dashboard over WebSockets.

**Data → Analysis → Detection → Prediction → Optimization → Decision → Real-Time Monitoring**

> ⚠️ **Disclaimer:** decision-support prototype. Risk scores and
> recommendations are heuristic and **not** scientifically or medically
> validated. The city data is simulated (correlated scenario engine).

---

## What it does (all verified working)

| Capability | Implementation |
|---|---|
| Correlated city simulation | 6 zones (Coimbatore model), rain → speed → congestion → response-time chains, accident → demand → hospital-load chains, scenario injection (storm / major accident / multi-crisis / closure) |
| Ingestion pipeline | validation → dedup → outlier clipping → UTC normalisation → SQL persistence |
| Analytics | Pandas engine: rain↔speed correlation, congestion by hour, incidents by condition, demand by zone/severity, occupancy trends |
| ML: congestion 15-30 min | baseline/LogReg/RF/XGBoost compared — **Random Forest, ROC-AUC 0.881, F1 0.564** (thresholds tuned, recall-constrained selection) |
| ML: demand next 30 min | **Ridge, RMSE −30.5% vs seasonal-naive** |
| ML: hospital load 30-60 min | honest result — **persistence baseline kept** (documented, not faked) |
| Anomaly detection | zone/hour statistical rules + Isolation Forest |
| Risk engine | transparent, configurable weighted score with per-factor contributions |
| Optimization | **OR-Tools CP-SAT** ambulance assignment (severity-weighted ETA minimisation, capacity + critical-must-serve constraints, alternatives reported); SciPy Hungarian fallback |
| Decision engine | grounded recommendations — every reason cites the numbers that triggered it |
| Real-time | WebSocket hub, 7 channel types, auto-reconnecting client |
| Explainability | SHAP per-prediction factors + global importance, rendered as factor bars |
| What-if lab | sliders re-run the SAME models on modified features → before/after + new recommendations |
| Assistant | grounded Q&A ("why is Zone B critical?") — never invents statistics |
| Command center | React 18 + TS + Vite + Tailwind: 9 pages, live Leaflet map, KPI cards, Recharts, live feed |

Full build log with per-phase exit criteria: [`docs/phases.md`](docs/phases.md)

---

## Quickstart

### Option A — full stack with Docker

```bash
cp .env.example .env
docker compose up --build
```

| Service | URL |
|---|---|
| Command center | http://localhost:5173 |
| API docs | http://localhost:8000/docs |
| Health | http://localhost:8000/api/v1/health |
| PostgreSQL / Redis | localhost:5432 / 6379 |

### Option B — local dev without Docker (SQLite, zero setup)

```bash
cp .env.example .env
python3 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt -r backend/requirements-dev.txt

uvicorn backend.main:app --port 8000            # terminal 1 — API + live sim
cd frontend && npm install && npm run dev       # terminal 2 — UI on :5173
```

### The 60-second demo

1. Open **http://localhost:5173/dashboard** — watch live KPIs, map and feed.
2. Open the **What-If Lab**, hit *Multi-crisis* (or raise the rain slider).
3. Watch the system react: anomaly flagged → congestion probability jumps →
   OR-Tools reassigns ambulances → new AI recommendations stream in over
   WebSocket → hospitals brace for load.

Equivalent CLI:

```bash
curl -X POST localhost:8000/api/v1/simulation/scenario \
  -H 'Content-Type: application/json' \
  -d '{"name":"MULTI_CRISIS","zone_id":"B"}'
curl localhost:8000/api/v1/overview | head -c 600
```

---

## Rebuild / verify / test everything

```bash
# backend gates
python scripts/verify_setup.py        # setup verification (9 checks)
pytest                                # 57 tests: models, simulators, pipeline,
                                      # analytics, ML, risk, optimizer, decisions,
                                      # API, WebSocket, assistant

# ML pipeline (regenerates datasets/ + models/ artifacts)
python scripts/generate_history.py --days 14
python scripts/train_models.py        # prints per-model metrics + selection rationale

# frontend gates
cd frontend && npm install
npm test                              # 5 vitest component tests
npm run build                         # strict tsc + vite production build
```

## Repository map

```
crisisflow-ai/
├── backend/
│   ├── core/            config (pydantic-settings), logging, domain constants
│   ├── api/v1/          routers: overview, data, analytics, predictions, risk,
│   │                    recommendations, simulation, assistant, health + /ws
│   ├── database/        SQLAlchemy models (9 tables), session, init+seed
│   ├── simulator/       6 correlated simulators, scenario engine, collectors
│   ├── services/        ingestion pipeline, orchestrator (the pipeline heart),
│   │                    WebSocket hub, what-if engine, grounded assistant
│   ├── analytics/       Pandas analytics + rolling baselines
│   ├── ml/              feature builders, training, registry (inference),
│   │                    anomaly detection, SHAP explainability
│   ├── optimization/    OR-Tools CP-SAT allocator (+ Hungarian fallback)
│   └── decision_engine/ transparent risk engine + recommendation rules
├── frontend/            React 18 + TS + Tailwind + Recharts + Leaflet
│   └── src/{pages,components,lib,tests}
├── scripts/             verify_setup · generate_history · train_models
├── notebooks/           exploratory_analysis.ipynb (EDA with matplotlib)
├── datasets/            generated parquet history (14 sim days)
├── models/              committed artifacts + metrics.json (reproducible)
├── docs/                architecture · phases · decisions (ADRs) · api ·
│                        database · ml · optimization
├── docker-compose.yml   postgres + redis + backend + frontend
└── tests/               57 pytest tests
```

## Tech stack

Python 3.11+ · FastAPI · WebSockets · Pydantic v2 · SQLAlchemy 2 ·
PostgreSQL 16 / SQLite · Redis (compose) · Pandas · NumPy · scikit-learn ·
XGBoost · SHAP · statsmodels-compatible baselines · Google OR-Tools ·
React 18 · TypeScript · Vite 5 · Tailwind CSS 3 · Recharts · Leaflet ·
pytest · Vitest · Docker Compose

## Documentation

- [`docs/architecture.md`](docs/architecture.md) — system design + data flow
- [`docs/phases.md`](docs/phases.md) — 20-phase build with exit criteria & results
- [`docs/decisions.md`](docs/decisions.md) — 13 ADRs (every documented assumption)
- [`docs/database.md`](docs/database.md) — schema reference
- [`docs/api.md`](docs/api.md) — endpoint reference
- [`docs/ml.md`](docs/ml.md) — methodology + actual measured results
- [`docs/optimization.md`](docs/optimization.md) — CP-SAT formulation

## Limitations

- Simulated data (correlated, scenario-driven) — real API connectors are a
  future interface implementation.
- Risk scores are transparent weighted heuristics, not validated instruments.
- The assistant answers from live structured data; an optional LLM layer
  (with `OPENAI_API_KEY`) operates under a strict no-invented-numbers prompt.
