# CrisisFlow AI — Architecture

> Real-Time Data & AI Decision Intelligence Platform.
> **Decision-support prototype.** Risk scores are heuristic and NOT scientifically
> or medically validated.

## 1. System overview

```
┌──────────────────────────────────────────────────────────┐
│                    DATA SOURCES (Phase 3)                 │
│  Traffic · Weather · Emergency · Hospital · Road incident │
│            (Python simulators, correlated events)         │
└──────────────────────────┬───────────────────────────────┘
                           ↓
┌──────────────────────────────────────────────────────────┐
│              DATA INGESTION LAYER (Phase 4)               │
│        validation → cleaning → normalisation              │
│              Python · FastAPI · Pandas                    │
└──────────────────────────┬───────────────────────────────┘
                           ↓
┌──────────────────────────────────────────────────────────┐
│                  STORAGE (Phase 2)                        │
│   PostgreSQL (historical)      Redis (cache/pubsub)       │
└──────────────────────────┬───────────────────────────────┘
                           ↓
┌──────────────────────────────────────────────────────────┐
│                 ANALYTICS ENGINE (Phase 5)                │
│                 Pandas · NumPy · EDA                      │
└──────────────────────────┬───────────────────────────────┘
                           ↓
        ┌──────────────────┴──────────────────┐
        ↓                                     ↓
┌──────────────────────┐            ┌──────────────────────┐
│      ML ENGINE       │            │  OPTIMIZATION ENGINE │
│  (Phases 6-9, 18)    │            │       (Phase 11)     │
│ congestion forecast  │            │  OR-Tools ambulance  │
│ emergency demand     │            │  + hospital alloc.   │
│ hospital load        │            │  min expected        │
│ anomaly detection    │            │  response time       │
│ SHAP explainability  │            │                      │
└──────────┬───────────┘            └──────────┬───────────┘
           └──────────────────┬────────────────┘
                              ↓
┌──────────────────────────────────────────────────────────┐
│              DECISION ENGINE (Phases 10, 12)              │
│     risk scoring + actionable recommendations             │
└──────────────────────────┬───────────────────────────────┘
                           ↓
┌──────────────────────────────────────────────────────────┐
│           API + REAL-TIME LAYER (Phases 13-14)            │
│             FastAPI REST  +  WebSockets                   │
└──────────────────────────┬───────────────────────────────┘
                           ↓
┌──────────────────────────────────────────────────────────┐
│          COMMAND CENTER (Phases 15-17)                    │
│   React · TypeScript · Vite · Tailwind · Leaflet          │
│   KPIs · live map · predictions · what-if · assistant     │
└──────────────────────────────────────────────────────────┘
```

## 2. Core principle (data flow)

```
DATA → ANALYSIS → DETECTION → PREDICTION → OPTIMIZATION → DECISION → REAL-TIME MONITORING
```

## 3. Simulated domain (correlated, not random)

The simulators implement explicit causal chains:

```
Heavy rainfall → traffic speed ↓ → congestion ↑ → emergency response time ↑
Road accident  → congestion ↑ → ambulance demand ↑ → hospital load ↑
Hospital overload + emergency demand ↑ → resource-allocation problem
```

This is what makes the demo meaningful: at 10:30 you inject an accident +
heavy rain, and the system *detects, predicts, optimises and recommends* —
with the dashboard updating live.

## 4. Database schema (Phase 2 contract)

| Table | Key columns |
|---|---|
| `traffic_data` | id, timestamp, zone_id, vehicle_count, average_speed, congestion_level |
| `weather_data` | id, timestamp, zone_id, temperature, rainfall, humidity, wind_speed, weather_condition |
| `emergency_events` | id, timestamp, zone_id, event_type, severity, latitude, longitude, status |
| `hospitals` | id, name, zone_id, total_beds, occupied_beds, emergency_capacity |
| `ambulances` | id, zone_id, status, latitude, longitude, availability |
| `road_incidents` | id, timestamp, zone_id, incident_type, severity, status |
| `predictions` | id, timestamp, zone_id, risk_type, probability, prediction_horizon |
| `recommendations` | id, timestamp, recommendation_type, priority, action, reason, expected_impact, status |

Indexes on `(timestamp)` and `(zone_id, timestamp)` for time-range queries.

## 5. Pages (Phase 15+)

`/` landing · `/dashboard` command center · `/analytics` · `/predictions` ·
`/incidents` · `/resources` · `/recommendations` · `/simulation` (what-if) ·
`/model-performance`

## 6. AI assistant guardrail (Phase 19)

LLM never invents numbers:

```
Database → Analytics → Structured context → LLM → Explanation
```

All live values in answers come from the database/model outputs passed as
grounded context.
