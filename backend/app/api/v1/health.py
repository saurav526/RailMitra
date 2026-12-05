"""Health check endpoint."""

from fastapi import APIRouter, Response, status

from app.chatbot.llm.client import get_gemini_client
from app.config import get_settings
from app.db.redis_client import check_redis_connection
from app.db.session import check_db_connection

router = APIRouter(tags=["health"])


@router.get("/health", summary="Service health check")
@router.get("/health/ready", summary="Service readiness probe")
async def health_check(response: Response) -> dict[str, object]:
    """Check API, PostgreSQL, Redis, and optional LLM availability."""
    settings = get_settings()
    postgres_ok = await check_db_connection()
    redis_ok = await check_redis_connection()
    llm_state = await get_gemini_client().health_status()

    all_ok = postgres_ok and redis_ok
    if not all_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return {
        "status": "ok" if all_ok else "degraded",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "env": settings.APP_ENV,
        "services": {
            "postgres": "up" if postgres_ok else "down",
            "redis": "up" if redis_ok else "down",
        },
        "llm": llm_state,
    }
