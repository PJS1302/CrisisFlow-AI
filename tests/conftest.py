"""Pytest fixtures for CrisisFlow backend tests.

Forces an in-memory SQLite URL via environment variable BEFORE the backend
config module is imported (env vars take precedence over .env files), so
tests never depend on a running PostgreSQL/Redis server.
"""

import os

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["ENVIRONMENT"] = "test"
