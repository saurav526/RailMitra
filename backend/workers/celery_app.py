"""Celery application and Beat schedule configuration."""

from collections.abc import Callable
from typing import Any

from app.config import get_settings

settings = get_settings()

try:
    from celery import Celery
    from celery.schedules import crontab

    celery_app = Celery(
        "railmitra",
        broker=settings.CELERY_BROKER_URL,
        backend=settings.CELERY_RESULT_BACKEND,
        include=[
            "workers.poll_live_status",
            "workers.refresh_schedules",
            "workers.send_alerts",
        ],
    )

    celery_app.conf.update(
        timezone="Asia/Kolkata",
        enable_utc=True,
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        task_acks_late=True,
        worker_prefetch_multiplier=1,
        beat_schedule={
            "poll-all-running-trains-every-90s": {
                "task": "workers.poll_live_status.poll_live_status_task",
                "schedule": 90.0,
            },
            "poll-priority-trains-every-30s": {
                "task": "workers.poll_live_status.poll_priority_trains_task",
                "schedule": 30.0,
            },
            "send-proactive-alerts-every-120s": {
                "task": "workers.send_alerts.send_alerts_task",
                "schedule": 120.0,
            },
            "refresh-static-schedules-daily": {
                "task": "workers.refresh_schedules.refresh_schedules_task",
                "schedule": crontab(hour=3, minute=0),
            },
        },
    )
except ImportError:  # pragma: no cover - allows testing worker logic without celery installed

    class _DummyCelery:
        def task(self, *args: Any, **kwargs: Any) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
            def _decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
                return fn

            return _decorator

    celery_app = _DummyCelery()  # type: ignore[assignment]
