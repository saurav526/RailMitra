"""Top-level API v1 router."""

from fastapi import APIRouter

from app.api.v1 import health, stations, trains

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(stations.router)
api_router.include_router(trains.router)
