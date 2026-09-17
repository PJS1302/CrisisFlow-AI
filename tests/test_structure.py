"""Phase 1 gate: the promised repository structure actually exists.

Keeps later phases honest — if a phase promises files, this suite verifies
the scaffold they land in.
"""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

REQUIRED_DIRS = [
    "backend/core",
    "backend/api/v1",
    "backend/database",
    "backend/models",
    "backend/services",
    "backend/simulator",
    "backend/analytics",
    "backend/ml",
    "backend/optimization",
    "backend/decision_engine",
    "frontend/src",
    "notebooks",
    "datasets",
    "models",
    "docs",
    "scripts",
    "tests",
]

REQUIRED_FILES = [
    "README.md",
    ".env.example",
    ".gitignore",
    "docker-compose.yml",
    "Makefile",
    "pytest.ini",
    "backend/main.py",
    "backend/requirements.txt",
    "backend/Dockerfile",
    "backend/core/config.py",
    "backend/core/logging.py",
    "backend/database/session.py",
    "backend/database/base.py",
    "backend/api/v1/health.py",
    "frontend/package.json",
    "frontend/vite.config.ts",
    "frontend/Dockerfile",
    "frontend/nginx.conf",
    "docs/architecture.md",
    "docs/phases.md",
    "docs/decisions.md",
    "scripts/verify_setup.py",
]


def test_required_dirs_exist() -> None:
    missing = [d for d in REQUIRED_DIRS if not (REPO_ROOT / d).is_dir()]
    assert missing == [], f"Missing directories: {missing}"


def test_required_files_exist() -> None:
    missing = [f for f in REQUIRED_FILES if not (REPO_ROOT / f).is_file()]
    assert missing == [], f"Missing files: {missing}"


def test_docker_compose_defines_all_services() -> None:
    content = (REPO_ROOT / "docker-compose.yml").read_text()
    for service in ("postgres:", "redis:", "backend:", "frontend:"):
        assert service in content, f"docker-compose.yml missing service: {service}"
