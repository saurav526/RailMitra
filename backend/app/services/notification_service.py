"""Proactive opt-in train alert subscription and deduplicated notification service."""

from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.channels.base import Channel, OutgoingMessage
from app.db.redis_client import get_redis_client
from app.models.subscription import Subscription
from app.models.user import User
from app.providers.provider_factory import ProviderChain
from app.services.cache_service import CacheService
from app.services.train_service import (
    LiveDataUnavailableError,
    TrainNotFoundError,
    get_live_status_service,
)
from app.utils.logger import get_logger
from app.utils.time_utils import now_ist

logger = get_logger(__name__)


class NotificationService:
    """Manages opt-in subscriptions and deduplicated delay/cancellation/platform alerts."""

    def __init__(self, redis_client: Any | None = None) -> None:
        self._redis = redis_client
        self._mem_dedup: set[str] = set()

    def _dedup_key(self, sub_id: int, event_type: str, value: str) -> str:
        return f"alert:sent:{sub_id}:{event_type}:{value}"

    async def _already_sent(self, key: str) -> bool:
        try:
            client = self._redis if self._redis is not None else get_redis_client()
            return bool(await client.get(key))
        except Exception:
            return key in self._mem_dedup

    async def _mark_sent(self, key: str, ttl_seconds: int = 21600) -> None:
        try:
            client = self._redis if self._redis is not None else get_redis_client()
            await client.set(key, "1", ex=ttl_seconds)
        except Exception:
            self._mem_dedup.add(key)

    async def subscribe_user(
        self,
        db: AsyncSession,
        external_id: str,
        channel: str,
        train_number: str,
        start_date: date | None = None,
        language: str = "en",
    ) -> Subscription:
        """Create or reactivate an opt-in alert subscription."""
        num = train_number.strip().zfill(5)
        target_date = start_date or now_ist().date()

        user = await db.scalar(select(User).where(User.external_id == external_id))
        if user is None:
            user = User(external_id=external_id, channel=channel, language=language)
            db.add(user)
            await db.flush()

        sub = await db.scalar(
            select(Subscription).where(
                Subscription.user_id == user.id,
                Subscription.train_number == num,
                Subscription.start_date == target_date,
            )
        )
        if sub is None:
            sub = Subscription(
                user_id=user.id,
                train_number=num,
                start_date=target_date,
                channel=channel,
                is_active=True,
            )
            db.add(sub)
        else:
            sub.is_active = True

        await db.commit()
        return sub

    async def unsubscribe_user(
        self,
        db: AsyncSession,
        external_id: str,
        train_number: str | None = None,
    ) -> int:
        """Deactivate alert subscriptions for a user (opt-out)."""
        user = await db.scalar(select(User).where(User.external_id == external_id))
        if user is None:
            return 0

        stmt = select(Subscription).where(
            Subscription.user_id == user.id,
            Subscription.is_active.is_(True),
        )
        if train_number:
            stmt = stmt.where(Subscription.train_number == train_number.strip().zfill(5))

        subs = (await db.scalars(stmt)).all()
        for s in subs:
            s.is_active = False
        await db.commit()
        return len(subs)

    async def evaluate_and_send_alerts(
        self,
        db: AsyncSession,
        cache: CacheService,
        chain: ProviderChain,
        channels: dict[str, Channel],
        delay_threshold_min: int = 15,
    ) -> dict[str, int]:
        """Check all active subscriptions and send deduplicated alerts."""
        stmt = (
            select(Subscription, User)
            .join(User, Subscription.user_id == User.id)
            .where(Subscription.is_active.is_(True))
        )
        rows = (await db.execute(stmt)).all()

        checked = 0
        sent = 0
        deduped = 0

        for sub, user in rows:
            checked += 1
            ch = channels.get(sub.channel)
            if ch is None:
                continue
            try:
                detail, _, _ = await get_live_status_service(
                    db, cache, chain, sub.train_number, target_date=sub.start_date
                )
            except (TrainNotFoundError, LiveDataUnavailableError):
                continue

            event_type: str | None = None
            event_val: str = ""
            out_msg: OutgoingMessage | None = None

            if detail.status == "cancelled":
                event_type = "cancelled"
                event_val = sub.start_date.isoformat()
                out_msg = OutgoingMessage(
                    text=(
                        f"⚠️ RailMitra Alert: Train {detail.train_no} ({detail.train_name}) "
                        f"is CANCELLED for {sub.start_date.isoformat()}."
                    ),
                    template_name="train_cancelled_alert",
                    template_params=[
                        detail.train_no,
                        detail.train_name,
                        sub.start_date.isoformat(),
                    ],
                    language=user.language,
                )
            elif detail.delay_minutes >= delay_threshold_min:
                # Bucket delay in 15-min increments so minor 1m jitter doesn't spam
                bucket = (detail.delay_minutes // 15) * 15
                event_type = "delay"
                event_val = str(bucket)
                next_name = detail.next_station.name if detail.next_station else "destination"
                eta_str = (
                    detail.next_station_eta.strftime("%I:%M %p").lstrip("0")
                    if detail.next_station_eta
                    else "--"
                )
                out_msg = OutgoingMessage(
                    text=(
                        f"🚆 RailMitra Alert: Train {detail.train_no} ({detail.train_name}) "
                        f"is running {detail.delay_minutes} min late. Next: {next_name} ({eta_str})."
                    ),
                    template_name="train_delay_alert",
                    template_params=[
                        detail.train_no,
                        detail.train_name,
                        str(detail.delay_minutes),
                        next_name,
                        eta_str,
                    ],
                    language=user.language,
                )

            if event_type and out_msg:
                d_key = self._dedup_key(sub.id, event_type, event_val)
                if await self._already_sent(d_key):
                    deduped += 1
                    continue
                if await ch.send(user.external_id, out_msg):
                    await self._mark_sent(d_key)
                    sent += 1

        summary = {"checked": checked, "sent": sent, "deduped": deduped}
        logger.info("Alert evaluation complete: %s", summary)
        return summary
