"""SQLAlchemy declarative base.

All ORM models (Phase 2) will inherit from `Base` so they share one
metadata registry and one set of database conventions.
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class for all CrisisFlow ORM models."""
