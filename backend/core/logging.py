"""Centralised logging configuration.

Simple, structured, level-driven console logging. Kept minimal on purpose —
we can swap in JSON logging when the project is containerised for production.
"""

import logging
import sys

LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def configure_logging(level: str = "INFO") -> None:
    """Configure the root logger once, idempotently."""
    root = logging.getLogger()
    if getattr(root, "_crisisflow_configured", False):
        root.setLevel(level.upper())
        return

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter(LOG_FORMAT, datefmt=DATE_FORMAT))
    root.handlers = [handler]
    root.setLevel(level.upper())
    root._crisisflow_configured = True  # type: ignore[attr-defined]

    # Quiet down noisy third-party loggers.
    for name in ("uvicorn.access", "sqlalchemy.engine"):
        logging.getLogger(name).setLevel(logging.WARNING)
