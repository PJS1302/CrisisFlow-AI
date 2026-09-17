"""CrisisFlow AI backend package.

Real-time data & AI decision intelligence platform.
Layout (each subpackage is filled in during its own build phase):

- core/            configuration + logging (Phase 1)
- api/             FastAPI routers (Phase 1 skeleton, Phase 13 expansion)
- database/        SQLAlchemy engine/session/base (Phase 1 skeleton, Phase 2 models)
- models/          SQLAlchemy ORM tables (Phase 2)
- services/        business logic / ingestion pipeline (Phase 4)
- simulator/       correlated data simulators (Phase 3)
- analytics/       Pandas/NumPy analytics + EDA support (Phase 5)
- ml/              forecasting + anomaly detection models (Phases 6-9, 18)
- optimization/    OR-Tools ambulance/hospital allocation (Phase 11)
- decision_engine/ risk scoring + recommendations (Phases 10, 12)
"""

__version__ = "0.1.0"
