"""Daily Celery stub task to refresh static schedule data."""

from typing import Any

from app.utils.logger import get_logger
from workers.celery_app import celery_app

logger = get_logger(__name__)


@celery_app.task(name="workers.refresh_schedules.refresh_schedules_task")
def refresh_schedules_task() -> dict[str, Any]:
    """Stub hook to trigger the static data pipeline on a daily schedule."""
    logger.info("refresh_schedules_task triggered (stub: static data is pre-seeded)")
    return {"status": "skipped", "reason": "static_pipeline_stub"}
