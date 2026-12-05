"""Periodic Celery task to evaluate and send proactive train alerts."""

import asyncio
from typing import Any

from app.channels.sms import SMSChannel
from app.channels.telegram import TelegramChannel
from app.channels.whatsapp import WhatsAppChannel
from app.db.session import get_session_maker
from app.providers.provider_factory import get_provider_chain
from app.services.cache_service import CacheService
from app.services.notification_service import NotificationService
from workers.celery_app import celery_app


async def run_alerts_batch() -> dict[str, int]:
    """Run one alert evaluation pass across all active subscriptions."""
    session_maker = get_session_maker()
    channels = {
        "telegram": TelegramChannel(),
        "whatsapp": WhatsAppChannel(),
        "sms": SMSChannel(),
    }
    svc = NotificationService()
    async with session_maker() as db:
        return await svc.evaluate_and_send_alerts(
            db=db,
            cache=CacheService(),
            chain=get_provider_chain(),
            channels=channels,
        )


@celery_app.task(name="workers.send_alerts.send_alerts_task")
def send_alerts_task() -> dict[str, Any]:
    """Celery task: check active subscriptions and send deduplicated alerts."""
    return asyncio.run(run_alerts_batch())
