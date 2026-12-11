"""FastAPI application entry point for RailMitra."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.chatbot.engine import _get_cached_catalog, get_chat_engine
from app.chatbot.safety.detector import check_emergency_contacts_freshness
from app.config import get_settings
from app.db.redis_client import close_redis_client
from app.db.session import get_engine, get_session_maker
from app.utils.logger import configure_logging, get_logger

settings = get_settings()
configure_logging(settings.LOG_LEVEL)
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Manage startup and shutdown lifecycle."""
    logger.info(f"Starting {settings.APP_NAME} v{settings.APP_VERSION} ({settings.APP_ENV})")
    check_emergency_contacts_freshness()
    # Preload NLU classifier and entity catalog at startup so the first user request is fast.
    if settings.APP_ENV != "test":
        try:
            get_chat_engine()
            async with get_session_maker()() as session:
                await _get_cached_catalog(session)
        except Exception as exc:
            logger.warning("Startup NLU/catalog preload skipped: %s", exc)
    yield
    await close_redis_client()
    await get_engine().dispose()
    logger.info(f"Shutting down {settings.APP_NAME}")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Multilingual Indian Railways live status chatbot API",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    """Return consistent {error: {code, message, details}} JSON payloads."""
    code_map = {
        400: "BAD_REQUEST",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        429: "RATE_LIMITED",
        503: "SERVICE_UNAVAILABLE",
    }
    if isinstance(exc.detail, dict) and "error" in exc.detail:
        return JSONResponse(status_code=exc.status_code, content=exc.detail)
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": code_map.get(exc.status_code, f"HTTP_{exc.status_code}"),
                "message": str(exc.detail),
                "details": None,
            }
        },
    )


app.include_router(api_router, prefix=settings.API_V1_PREFIX)
