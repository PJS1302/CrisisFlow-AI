# CrisisFlow AI — Build Phases & Exit Criteria

Each phase ends with a verification gate (tests + runnable check) before the
next phase starts. Status is updated as phases complete.

| # | Phase | Key deliverables | Exit criteria | Status |
|---|-------|------------------|---------------|--------|
| 1 | Architecture + repository setup | Full folder structure, configs, README, .env.example, docker-compose skeleton, verify script, health API | `python scripts/verify_setup.py` all-PASS; `pytest` green; `npm run build` green | ✅ **DONE** |
| 2 | PostgreSQL + database models | SQLAlchemy models for all 8 tables, Alembic migrations, seed script | Models create in SQLite **and** Postgres; seed + CRUD tests pass | ⬜ |
| 3 | Data simulators | 5 correlated simulators + scenario engine (rainstorm, accident, multi-crisis) | Simulated series show documented correlations; tests assert relationships | ⬜ |
| 4 | Data ingestion pipeline | Validation, cleaning, dedup, outlier handling, aggregation, batch writer | Pipeline handles dirty data fixtures; DB row counts match expectations | ⬜ |
| 5 | EDA + analytics | `notebooks/exploratory_analysis.ipynb` + analytics service + /analytics API | Correlation analysis reproduces simulator relationships | ⬜ |
| 6 | Congestion ML | 15-30 min congestion classifier; baseline → LogReg → RF → XGBoost | Metrics table (accuracy/precision/recall/F1/ROC-AUC); model + report committed | ⬜ |
| 7 | Emergency-demand ML | 30-min demand regressor | MAE/RMSE/MAPE reported; beats naive baseline | ⬜ |
| 8 | Hospital-load ML | 30-60 min occupancy forecast | MAE/RMSE reported; traffic+weather+demand features beat univariate | ⬜ |
| 9 | Anomaly detection | Isolation Forest detectors (traffic, demand, occupancy, response time) | Injected anomalies detected with low false-positive rate on normal periods | ⬜ |
| 10 | Risk engine | Transparent, configurable zone risk score | Unit tests pin the scoring math; config changes reflected in output | ⬜ |
| 11 | OR-Tools optimization | Ambulance + hospital allocation | Optimal assignment found; constraint tests (no ambulance, overload) pass | ⬜ |
| 12 | Decision engine | Combines predictions+anomalies+risk+optimization → recommendations | End-to-end scenario produces the Phase-12 example output | ⬜ |
| 13 | FastAPI APIs | Versioned REST for data, predictions, incidents, resources, recommendations | OpenAPI complete; API tests green | ⬜ |
| 14 | WebSockets | 7 live channels (traffic, weather, emergency, hospital, risk, prediction, recommendation) | WS integration test receives all channel types | ⬜ |
| 15 | React dashboard | Router + 9 pages + KPI cards, charts, incidents feed | Component tests green; dashboard renders live data | ⬜ |
| 16 | Live map | Leaflet zone map with color-coded risk + incidents | Map renders with simulated zones; interactions work | ⬜ |
| 17 | What-if simulator | Sliders (rain, traffic, closures, demand) → re-run models → before/after | Scenario change flips risk + recommendations as expected | ⬜ |
| 18 | Explainable AI | SHAP global + per-prediction explanations | Factor bars shown on /predictions; SHAP values stable across runs | ⬜ |
| 19 | LLM assistant | Grounded Q&A over structured context | Answers contain only DB/model numbers; refusal path when context missing | ⬜ |
| 20 | Testing + Docker + docs | Full-stack docker compose, README/docs complete | `docker compose up` runs whole pipeline end-to-end | ⬜ |

## Demo scenario (final acceptance)

> "At 10:30, I introduced a simulated road accident and heavy rainfall. The
> system detected the anomaly, predicted congestion, recalculated emergency
> demand, ran the optimization model, and recommended a different ambulance
> allocation — all while the dashboard updated in real time."
