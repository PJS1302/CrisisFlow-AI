#!/usr/bin/env python3
"""CrisisFlow AI — Phase 1 setup verification gate.

Run from the repository root:
    python scripts/verify_setup.py

Checks (exit code 0 only if every hard check passes):
  1. Python version >= 3.10
  2. Core runtime dependencies importable (FastAPI, SQLAlchemy, pydantic-settings)
  3. Configuration loads and parses
  4. Database engine connects (soft check: warns if PostgreSQL is not running,
     because local dev defaults to SQLite via .env)
  5. The FastAPI app builds and registers its routes
  6. Repository structure matches the Phase 1 specification
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

PASS, FAIL, WARN = "PASS", "FAIL", "WARN"
results: list[tuple[str, str, str]] = []  # (status, check, detail)


def record(status: str, check: str, detail: str = "") -> None:
    results.append((status, check, detail))
    icon = {"PASS": "✅", "FAIL": "❌", "WARN": "⚠️ "}[status]
    line = f"{icon} {status.ljust(4)} {check}"
    if detail:
        line += f" — {detail}"
    print(line)


def main() -> int:
    print("=" * 64)
    print("CrisisFlow AI — Phase 1 verification")
    print("=" * 64)

    # 1. Python version
    v = sys.version_info
    if v >= (3, 10):
        record(PASS, f"Python {v.major}.{v.minor}.{v.micro}")
    else:
        record(FAIL, "Python version", "need >= 3.10")

    # 2. Core dependencies
    for mod in ("fastapi", "uvicorn", "sqlalchemy", "pydantic_settings"):
        try:
            m = importlib.import_module(mod)
            record(PASS, f"import {mod}", getattr(m, "__version__", ""))
        except ImportError as exc:
            record(FAIL, f"import {mod}", f"{exc} — run: pip install -r backend/requirements.txt")

    # 3. Configuration
    try:
        from backend.core.config import get_settings

        s = get_settings()
        record(PASS, "config loads", f"env={s.environment}, db={'sqlite' if s.is_sqlite else 'postgresql'}")
    except Exception as exc:
        record(FAIL, "config loads", str(exc))
        _summary()
        return 1

    # 4. Database connectivity (soft — PostgreSQL only runs under Docker)
    try:
        from backend.database.session import check_database_connection

        if check_database_connection():
            record(PASS, "database connect", s.database_url.split("://")[0])
        else:
            record(WARN, "database connect", "unreachable — start docker compose or keep SQLite default in .env")
    except Exception as exc:
        record(WARN, "database connect", str(exc))

    # 5. App builds + routes registered
    try:
        from backend.main import app

        # OpenAPI schema is the definitive, version-stable route registry
        # (app.routes flattening differs across FastAPI versions).
        schema_paths = set(app.openapi()["paths"])
        expected = {"/", "/api/v1/health"}
        missing = expected - schema_paths
        if missing:
            record(FAIL, "FastAPI routes", f"missing {missing}")
        else:
            record(PASS, "FastAPI app builds", f"{len(schema_paths)} documented routes")
    except Exception as exc:
        record(FAIL, "FastAPI app builds", str(exc))

    # 6. Repository structure
    required = [
        "README.md", ".env.example", "docker-compose.yml", "Makefile",
        "backend/main.py", "backend/core/config.py", "backend/database/session.py",
        "backend/api/v1/health.py", "backend/requirements.txt",
        "frontend/package.json", "frontend/vite.config.ts", "frontend/Dockerfile",
        "docs/architecture.md", "docs/phases.md", "docs/decisions.md",
    ]
    missing = [f for f in required if not (REPO_ROOT / f).is_file()]
    if missing:
        record(FAIL, "repo structure", f"missing files: {missing}")
    else:
        record(PASS, "repo structure", f"{len(required)} key files present")

    _summary()
    hard_failures = [r for r in results if r[0] == FAIL]
    print("\nRESULT:", "PHASE 1 VERIFIED ✅" if not hard_failures else "SETUP INCOMPLETE ❌")
    return 0 if not hard_failures else 1


def _summary() -> None:
    print("-" * 64)
    counts = {s: sum(1 for r in results if r[0] == s) for s in (PASS, FAIL, WARN)}
    print(f"Summary: {counts['PASS']} passed, {counts['FAIL']} failed, {counts['WARN']} warnings")


if __name__ == "__main__":
    raise SystemExit(main())
