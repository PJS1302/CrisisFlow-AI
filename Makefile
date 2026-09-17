# Convenience commands for CrisisFlow AI.
# Usage: make <target>   (run from the repository root)

.PHONY: install verify test dev-backend dev-frontend up down clean

## Install backend + frontend dependencies
install:
	python3 -m pip install -r backend/requirements.txt -r backend/requirements-dev.txt
	cd frontend && npm install

## Run the Phase 1 setup verification gate
verify:
	python3 scripts/verify_setup.py

## Run the backend test suite
test:
	python3 -m pytest

## Run backend dev server (http://localhost:8000, docs at /docs)
dev-backend:
	python3 -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000

## Run frontend dev server (http://localhost:5173)
dev-frontend:
	cd frontend && npm run dev

## Start the full stack with Docker Compose
up:
	docker compose up --build

## Stop the Docker stack
down:
	docker compose down

## Remove local dev database + caches
clean:
	rm -f crisisflow.db
	rm -rf .pytest_cache backend/__pycache__ **/__pycache__
