"""Periodic Celery task to poll live train statuses and populate Redis cache."""

import asyncio
import time
from datetime import date
from typing import Any

from app.config import get_settings
from app.providers.provider_factory import ProviderChain, get_provider_chain
from app.services.cache_service import CacheService
from app.services.eta_service import recompute_downstream_etas
from app.utils.logger import configure_logging, get_logger
from workers.celery_app import celery_app

settings = get_settings()
configure_logging(settings.LOG_LEVEL)
logger = get_logger(__name__)


async def _poll_single_train(
    train_no: str,
    start_date: date,
    chain: ProviderChain,
    cache: CacheService,
    semaphore: asyncio.Semaphore,
    timeout_seconds: float,
) -> bool:
    """Fetch, recompute ETAs, and cache a single train with bounded concurrency and timeout."""
    async with semaphore:
        try:
            detail = await asyncio.wait_for(
                chain.get_live_status(train_no, start_date),
                timeout=timeout_seconds,
            )
            detail = recompute_downstream_etas(
                detail,
                max_recovery_per_section=settings.MAX_DELAY_RECOVERY_PER_SECTION,
            )
            await cache.set_status(detail)
            return True
        except Exception as exc:
            logger.warning("Failed polling train %s (%s): %s", train_no, start_date, exc)
            return False


async def run_poll_batch(
    chain: ProviderChain | None = None,
    cache: CacheService | None = None,
    priority_only: bool = False,
    max_concurrency: int = 5,
    per_train_timeout: float = 10.0,
) -> dict[str, Any]:
    """Poll active (or priority) trains concurrently and return batch summary."""
    t0 = time.monotonic()
    active_chain = chain or get_provider_chain()
    active_cache = cache or CacheService()

    try:
        running = await active_chain.get_running_trains()
    except Exception as exc:
        duration_ms = int((time.monotonic() - t0) * 1000)
        logger.error("Poll batch aborted: could not fetch running trains: %s", exc)
        return {
            "trains_polled": 0,
            "succeeded": 0,
            "failed": 0,
            "duration_ms": duration_ms,
            "priority_only": priority_only,
        }

    if priority_only:
        priority_set = set(await active_cache.get_priority_trains())
        targets = [(t, d) for t, d in running if t in priority_set]
    else:
        targets = running

    semaphore = asyncio.Semaphore(max_concurrency)
    results = await asyncio.gather(
        *[
            _poll_single_train(t_no, s_date, active_chain, active_cache, semaphore, per_train_timeout)
            for t_no, s_date in targets
        ]
    )

    succeeded = sum(1 for r in results if r)
    failed = len(results) - succeeded
    duration_ms = int((time.monotonic() - t0) * 1000)

    summary = {
        "trains_polled": len(targets),
        "succeeded": succeeded,
        "failed": failed,
        "duration_ms": duration_ms,
        "priority_only": priority_only,
    }
    logger.info("Poll batch complete: %s", summary)
    return summary


@celery_app.task(name="workers.poll_live_status.poll_live_status_task")
def poll_live_status_task() -> dict[str, Any]:
    """Celery task: poll all currently running trains every 90s."""
    return asyncio.run(run_poll_batch(priority_only=False))


@celery_app.task(name="workers.poll_live_status.poll_priority_trains_task")
def poll_priority_trains_task() -> dict[str, Any]:
    """Celery task: poll recently queried priority trains every 30s."""
    return asyncio.run(run_poll_batch(priority_only=True))
