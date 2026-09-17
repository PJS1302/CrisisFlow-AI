"""Pytest fixtures for CrisisFlow backend tests.

Forces a file-based SQLite test database (threads share file DBs; in-memory
DBs are per-connection) BEFORE backend modules are imported, and disables the
background simulation loop so tests drive cycles manually and deterministically.
"""

import os

os.environ["DATABASE_URL"] = "sqlite:///./crisisflow_test.db"
os.environ["ENVIRONMENT"] = "test"
os.environ["SIMULATION_TICK_SECONDS"] = "3600"
