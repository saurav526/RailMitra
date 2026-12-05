"""Provider health, LLM metrics, and admin control endpoints."""

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.trains import get_cache_service, get_chain
from app.chatbot.llm.prompts import get_llm_metrics
from app.config import get_settings
from app.db.session import get_db
from app.models.chat_log import ChatLog
from app.providers.provider_factory import ProviderChain
from app.schemas.chat import ChatLogOut, PaginatedChatLogs
from app.services.cache_service import CacheService

router = APIRouter(prefix="/providers", tags=["providers"])
metrics_router = APIRouter(tags=["metrics"])
admin_router = APIRouter(prefix="/admin/mock", tags=["admin"])
admin_logs_router = APIRouter(prefix="/admin", tags=["admin"])


def _verify_admin_key(x_admin_key: str | None = Header(default=None, alias="X-Admin-Key")) -> None:
    """Require ADMIN_API_KEY to be configured and matched in X-Admin-Key header."""
    configured = get_settings().ADMIN_API_KEY
    if not configured or x_admin_key != configured:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin endpoints are disabled or invalid X-Admin-Key",
        )


@router.get("/health", summary="Provider chain health and cache hit rate")
async def providers_health_endpoint(
    chain: ProviderChain = Depends(get_chain),
    cache: CacheService = Depends(get_cache_service),
) -> dict[str, object]:
    """Report each provider's health, circuit breaker state, and Redis cache stats."""
    providers = await chain.get_health()
    cache_stats = await cache.get_cache_stats()
    return {
        "providers": providers,
        "cache": cache_stats,
    }


@admin_router.post(
    "/force-delay",
    dependencies=[Depends(_verify_admin_key)],
    summary="Force a delay (minutes) for a train in the mock simulator",
)
async def force_delay_endpoint(
    train_no: str = Query(..., min_length=1),
    minutes: int | None = Query(None, ge=-15, le=600),
    chain: ProviderChain = Depends(get_chain),
) -> dict[str, object]:
    mock = chain.get_mock_provider()
    if mock is None:
        raise HTTPException(status_code=400, detail="Mock provider is not active in PROVIDER_CHAIN")
    mock.force_delay(train_no, minutes)
    return {"train_no": train_no.zfill(5), "forced_delay_minutes": minutes}


@admin_router.post(
    "/force-cancel",
    dependencies=[Depends(_verify_admin_key)],
    summary="Force cancellation state for a train in the mock simulator",
)
async def force_cancel_endpoint(
    train_no: str = Query(..., min_length=1),
    enabled: bool = Query(True),
    chain: ProviderChain = Depends(get_chain),
) -> dict[str, object]:
    mock = chain.get_mock_provider()
    if mock is None:
        raise HTTPException(status_code=400, detail="Mock provider is not active in PROVIDER_CHAIN")
    mock.force_cancel(train_no, enabled=enabled)
    return {"train_no": train_no.zfill(5), "forced_cancel": enabled}


@admin_router.post(
    "/outage",
    dependencies=[Depends(_verify_admin_key)],
    summary="Simulate a mock provider outage",
)
async def simulate_outage_endpoint(
    enabled: bool = Query(True),
    chain: ProviderChain = Depends(get_chain),
) -> dict[str, object]:
    mock = chain.get_mock_provider()
    if mock is None:
        raise HTTPException(status_code=400, detail="Mock provider is not active in PROVIDER_CHAIN")
    mock.set_outage(enabled)
    return {"outage_enabled": enabled}


@metrics_router.get("/metrics", summary="Expose LLM fallback and chat metrics")
async def metrics_endpoint() -> dict[str, object]:
    """Return LLM call counters, fallback rate, and failure counts."""
    return get_llm_metrics().snapshot()


@admin_logs_router.get(
    "/chat-logs",
    response_model=PaginatedChatLogs,
    dependencies=[Depends(_verify_admin_key)],
    summary="List paginated chat logs with optional low-confidence/fallback filter",
)
async def list_chat_logs_endpoint(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    low_confidence_only: bool = Query(False, description="Filter fallback or confidence < 0.5"),
    db: AsyncSession = Depends(get_db),
) -> PaginatedChatLogs:
    """Return paginated masked chat logs for NLU quality review."""
    filters = []
    if low_confidence_only:
        filters.append((ChatLog.intent == "fallback") | (ChatLog.confidence < 0.5))

    count_stmt = select(func.count(ChatLog.id))
    if filters:
        count_stmt = count_stmt.where(*filters)
    total = int((await db.scalar(count_stmt)) or 0)

    stmt = (
        select(ChatLog)
        .where(*filters)
        .order_by(ChatLog.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = (await db.scalars(stmt)).all()
    return PaginatedChatLogs(
        items=[ChatLogOut.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
    )
