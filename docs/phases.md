# CrisisFlow AI — Build Phases & Exit Criteria

Each phase ended with a verification gate before the next started. Final status:

| # | Phase | Key deliverables | Verification gate | Status |
|---|-------|------------------|-------------------|--------|
| 1 | Architecture + repo setup | Full structure, configs, README, compose skeleton | verify_setup 9/9 · pytest 9/9 · vite build ✓ | ✅ |
| 2 | PostgreSQL + database models | SQLAlchemy 2.0 models, 8 spec tables + hospital_status_log (ADR-008), seeds | insert/query/unique-constraint tests on SQLite+Postgres driver | ✅ |
| 3 | Data simulators | 6 correlated simulators + scenario engine | tests assert rain↓speed / rain↑incidents / rush↑congestion / determinism | ✅ |
| 4 | Ingestion pipeline | validation, dedup, outlier clipping, UTC normalisation, persistence | dirty-data fixture tests (dup/NaN/99999/bad-ts all handled) | ✅ |
| 5 | EDA + analytics | analytics engine + notebooks/exploratory_analysis.ipynb + /analytics API | correlation-sign tests; 14-day dataset in datasets/ | ✅ |
| 6 | Congestion ML | baseline/LogReg/RF/XGB, F1-tuned thresholds | **RF: AUC 0.881, F1 0.564, recall 0.567** (recall ≥ baseline rule) | ✅ |
| 7 | Emergency-demand ML | seasonal-naive/ridge/RF/XGB | **Ridge: RMSE 1.128 vs naive 1.622 (−30.5%)** | ✅ |
| 8 | Hospital-load ML | persistence/ridge/RF/XGB | **honest result: persistence kept** (no ML beat it ≥5% — documented) | ✅ |
| 9 | Anomaly detection | zone/hour statistical rules + Isolation Forest | injected 27-vs-8 spike detected; quiet periods → zero flags | ✅ |
| 10 | Risk engine | transparent weighted score, risk_config.json override | monotonicity + weight-transparency unit tests | ✅ |
| 11 | OR-Tools optimization | CP-SAT ambulance assignment + hospital choice + alternatives | assignment/scarcity/critical-priority/capacity tests | ✅ |
| 12 | Decision engine | grounded recommendations persisted | reason strings must cite triggering numbers (tested) | ✅ |
| 13 | FastAPI APIs | /overview, data, analytics, predictions, risk, recs, simulation | full TestClient suite | ✅ |
| 14 | WebSockets | /ws hub, 7 channel types, reconnect-safe client | WS integration test receives all channels | ✅ |
| 15 | React dashboard | 9 pages, KPI cards, live feed, charts | strict tsc + vite build + 5 vitest UI tests | ✅ |
| 16 | Live map | Leaflet zone map, risk-coloured circles, popups | renders in dashboard; offline-degradable | ✅ |
| 17 | What-if simulator | sliders → same models recomputed → before/after + recs | API test: heavy inputs raise risk | ✅ |
| 18 | Explainable AI | SHAP (TreeExplainer) + importance fallback, FactorBars UI | factor attribution tests | ✅ |
| 19 | LLM assistant | grounded rule engine; optional LLM w/ strict context prompt | answers must cite snapshot numbers (tested) | ✅ |
| 20 | Testing + Docker + docs | 57 backend tests, vitest, full compose, docs/ | docker compose up → end-to-end demo | ✅ |

## The demo scenario (works now)

```bash
# terminal 1                          # terminal 2
uvicorn backend.main:app --port 8000  cd frontend && npm run dev
# browse http://localhost:5173/dashboard, then:
curl -X POST localhost:8000/api/v1/simulation/scenario \
     -H 'Content-Type: application/json' -d '{"name":"MULTI_CRISIS","zone_id":"B"}'
```
Watch the dashboard: anomaly detected → congestion prediction jumps →
optimizer reassigns ambulances → new recommendations arrive over WebSocket.
