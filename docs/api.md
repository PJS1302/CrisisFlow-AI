# CrisisFlow AI — API Reference

Base URL: `/api/v1` · interactive docs at `http://localhost:8000/docs`.

## System
| Method | Path | Description |
|---|---|---|
| GET | `/` | service index |
| GET | `/api/v1/health` | app + database probe |
| GET | `/openapi.json` | generated OpenAPI schema |

## Live state (Phase 13)
| Method | Path | Description |
|---|---|---|
| GET | `/overview` | full dashboard snapshot (KPIs, zones+risk+predictions, hospitals, ambulances, incidents, anomalies, recommendations, feed) |
| GET | `/zones` | zone catalogue |
| GET | `/emergencies?status=&limit=` | emergency events (DB) |
| GET | `/incidents?active=true\|false` | live in-memory or historical incidents |
| GET | `/resources` | hospitals + ambulance fleet live state |

## Analytics & ML
| Method | Path | Description |
|---|---|---|
| GET | `/analytics/summary?days=3` | congestion by hour, rain↔speed correlation, incidents by condition, demand by zone, occupancy trend |
| GET | `/predictions?zone=` | per-zone congestion probability + demand forecast with SHAP factors |
| GET | `/risk` | zone risk scores with sub-risks + weights |
| GET | `/model/performance` | full training report (all candidates, selection rationale, thresholds, importances) |

## Decisions
| Method | Path | Description |
|---|---|---|
| GET | `/recommendations?limit=` | decision log (DB) |
| PATCH | `/recommendations/{id}` | `{ "status": "ACKNOWLEDGED" \| "DISMISSED" \| "COMPLETED" }` |

## Simulation control
| Method | Path | Description |
|---|---|---|
| POST | `/simulation/whatif` | `{rain_pct, traffic_pct, closures, demand_pct, zone_id?}` → before/after recomputation |
| POST | `/simulation/scenario` | `{name: HEAVY_RAINFALL\|MAJOR_ACCIDENT\|MULTI_CRISIS\|ROAD_CLOSURE, zone_id?}` |
| POST | `/simulation/tick?cycles=n` | advance the pipeline manually (tests/demos) |

## Assistant
| Method | Path | Description |
|---|---|---|
| POST | `/assistant/ask` | `{question}` → grounded answer + what it was grounded in |

## WebSocket
`ws://localhost:8000/ws` — streams: `traffic_update`, `weather_update`,
`emergency_update`, `hospital_update`, `risk_update`, `prediction_update`,
`recommendation_update` (+ keepalive `ping`).

Message shape: `{ "type": "...", "payload": {...}, "timestamp": "ISO-8601" }`
