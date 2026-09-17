# CrisisFlow AI — Database Schema

Engine: SQLAlchemy 2.0 (works on SQLite dev default and PostgreSQL — ADR-001).
Default DB: `sqlite:///./crisisflow.db` · Docker Compose: PostgreSQL 16.
Tables are created idempotently at startup (`backend/database/init_db.py`),
which also seeds hospitals and the ambulance fleet.

## Time-series tables
| table | columns | indexes |
|---|---|---|
| `traffic_data` | id, timestamp, zone_id, vehicle_count, average_speed, congestion_level | (timestamp), (zone_id, timestamp) |
| `weather_data` | id, timestamp, zone_id, temperature, rainfall, humidity, wind_speed, weather_condition | (timestamp), (zone_id, timestamp) |
| `emergency_events` | id, timestamp, zone_id, event_type, severity, latitude, longitude, status | (timestamp), (zone_id, timestamp) |
| `road_incidents` | id, timestamp, zone_id, incident_type, severity, status | (timestamp), (zone_id, timestamp) |
| `hospital_status_log` *(ADR-008 extension)* | id, timestamp, hospital_id, occupied_beds, emergency_occupancy, total_beds, emergency_capacity | (timestamp), (hospital_id, timestamp) |

## Current-state tables (one row per entity, upserted each cycle)
| table | columns | notes |
|---|---|---|
| `hospitals` | id (pk), name (unique), zone_id, latitude, longitude, total_beds, occupied_beds, emergency_capacity, emergency_occupancy | seeded from `core/constants.py` |
| `ambulances` | code (pk), zone_id, status, latitude, longitude, availability | seeded fleet of 10 |

## Intelligence tables
| table | columns |
|---|---|
| `predictions` | id, timestamp, zone_id, risk_type (CONGESTION / EMERGENCY_DEMAND / HOSPITAL_LOAD), probability, value, prediction_horizon, model_version, top_factors (JSON) |
| `recommendations` | id, timestamp, zone_id, recommendation_type, priority, action, reason, expected_impact, status (PENDING/ACKNOWLEDGED/DISMISSED/COMPLETED) |

## Conventions
- All timestamps timezone-aware UTC.
- Enum-like values are `String` + validated at the API layer (portable across
  SQLite/Postgres).
- Severity scale: LOW < MEDIUM < HIGH < CRITICAL.
- Event ids are millisecond-timestamp-based → collision-free across restarts.
