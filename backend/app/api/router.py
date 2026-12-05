"""Top-level API v1 router."""

from fastapi import APIRouter

from app.api.v1 import chat, health, providers, stations, trains, webhooks

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(stations.router)
api_router.include_router(trains.router)
api_router.include_router(chat.router)
api_router.include_router(chat.sessions_router)
api_router.include_router(webhooks.router)
api_router.include_router(providers.router)
api_router.include_router(providers.metrics_router)
api_router.include_router(providers.admin_router)
api_router.include_router(providers.admin_logs_router)
