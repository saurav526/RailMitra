"""Handler for cancellations intent."""

from app.chatbot.dialogue.state_manager import DialogueState
from app.chatbot.handlers.base import BaseHandler, BotReply, HandlerContext, age_minutes, format_weekdays
from app.chatbot.nlu.entity_extractor import ExtractedEntities
from app.services.train_service import (
    LiveDataUnavailableError,
    TrainNotFoundError,
    get_live_status_service,
    get_train_by_number,
)
from app.utils.time_utils import runs_on_date


class CancellationsHandler(BaseHandler):
    """Check whether a train is cancelled or running on the requested date."""

    async def handle(
        self,
        entities: ExtractedEntities,
        state: DialogueState,
        ctx: HandlerContext,
    ) -> BotReply:
        train_no = entities.train_number or state.last_train
        if not train_no:
            return BotReply(text_key="ask_train_number")

        train = await get_train_by_number(ctx.db, train_no)
        if train is None:
            return BotReply(text_key="train_not_found", template_vars={"train_no": train_no})

        if entities.travel_date and not runs_on_date(train.runs_on, entities.travel_date):
            return BotReply(
                text_key="train_not_running_on_date",
                template_vars={
                    "train_no": train.number,
                    "train_name": train.name,
                    "date_str": entities.travel_date.strftime("%d %b %Y"),
                    "weekdays": format_weekdays(train.runs_on),
                },
            )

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
                template_vars={
                    "train_no": detail.train_no,
                    "train_name": detail.train_name,
                    "is_stale": detail.is_stale,
                    "updated_min_ago": age_minutes(age_sec),
                },
                data_age_seconds=age_sec,
            )

        return BotReply(
            text_key="not_cancelled",
            template_vars={
                "train_no": detail.train_no,
                "train_name": detail.train_name,
                "status": detail.status,
                "delay_minutes": detail.delay_minutes,
                "updated_min_ago": age_minutes(age_sec),
                "is_stale": detail.is_stale,
            },
            data_age_seconds=age_sec,
        )
