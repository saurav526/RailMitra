"""Handler for delay_info intent."""

from app.chatbot.dialogue.state_manager import DialogueState
from app.chatbot.handlers.base import BaseHandler, BotReply, HandlerContext, age_minutes
from app.chatbot.nlu.entity_extractor import ExtractedEntities
from app.services.train_service import (
    LiveDataUnavailableError,
    TrainNotFoundError,
    get_live_status_service,
)


class DelayInfoHandler(BaseHandler):
    """Report current train delay and whether downstream halts are recovering time."""

    async def handle(
        self,
        entities: ExtractedEntities,
        state: DialogueState,
        ctx: HandlerContext,
    ) -> BotReply:
        train_no = entities.train_number or state.last_train
        if not train_no:
            return BotReply(text_key="ask_train_number")

        try:
            detail, _, age_sec = await get_live_status_service(
                ctx.db, ctx.cache, ctx.chain, train_no, target_date=entities.travel_date
            )
        except TrainNotFoundError:
            return BotReply(text_key="train_not_found", template_vars={"train_no": train_no})
        except LiveDataUnavailableError:
            return BotReply(text_key="provider_unavailable", template_vars={"train_no": train_no})

        if detail.status == "cancelled":
            return BotReply(
                text_key="live_status_cancelled",
                template_vars={"train_no": detail.train_no, "train_name": detail.train_name},
                data_age_seconds=age_sec,
            )

        # Check if downstream stations show delay recovery
        downstream = [ev for ev in detail.stations if not ev.has_departed]
        trend = "steady"
        if detail.delay_minutes > 0 and downstream and downstream[-1].delay_minutes < detail.delay_minutes:
            trend = "recovering"

        return BotReply(
            text_key="delay_info",
            template_vars={
                "train_no": detail.train_no,
                "train_name": detail.train_name,
                "delay_minutes": detail.delay_minutes,
                "trend": trend,
                "next_station": detail.next_station.name if detail.next_station else None,
                "updated_min_ago": age_minutes(age_sec),
                "is_stale": detail.is_stale,
            },
            card=detail.model_dump(mode="json", exclude={"stations"}),
            data_age_seconds=age_sec,
        )
