"""API v1 router aggregator (Phase 13)."""

from fastapi import APIRouter

from backend.api.v1 import (analytics, assistant, data, health,
                            recommendations, simulation)

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(data.router)
api_v1_router.include_router(analytics.router)
api_v1_router.include_router(recommendations.router)
api_v1_router.include_router(simulation.router)
api_v1_router.include_router(assistant.router)
