"""API v1 package: versioned HTTP + WebSocket endpoints.

Phase 1: health router only. Phase 13/14 add data, prediction, risk,
recommendation, simulation and WebSocket routers here.
"""

from fastapi import APIRouter

from backend.api.v1 import health

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
