"""Handler for live_status intent."""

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


class LiveStatusHandler(BaseHandler):
    """Fetch live running status from train_service and format BotReply + card."""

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

        card = detail.model_dump(mode="json", exclude={"stations"})
        common_vars = {
            "train_no": detail.train_no,
            "train_name": detail.train_name,
            "delay_minutes": detail.delay_minutes,
            "last_station": detail.last_crossed_station.name if detail.last_crossed_station else None,
            "last_station_code": detail.last_crossed_station.code if detail.last_crossed_station else None,
            "next_station": detail.next_station.name if detail.next_station else None,
            "next_station_code": detail.next_station.code if detail.next_station else None,
            "next_eta": detail.next_station_eta,
            "next_scheduled": detail.next_station_scheduled,
            "expected_platform": detail.expected_platform,
            "progress_percent": detail.progress_percent,
            "updated_min_ago": age_minutes(age_sec),
            "is_stale": detail.is_stale,
        }

        if detail.status == "cancelled":
            return BotReply(
                text_key="live_status_cancelled",
                template_vars=common_vars,
                card=card,
                data_age_seconds=age_sec,
            )
        if detail.status == "not_started":
            return BotReply(
                text_key="live_status_not_started",
                template_vars=common_vars,
                card=card,
                data_age_seconds=age_sec,
            )
        if detail.status == "terminated":
            return BotReply(
                text_key="live_status_terminated",
                template_vars=common_vars,
                card=card,
                data_age_seconds=age_sec,
            )

        qrs = []
        if detail.next_station:
            qrs.append((f"Platform at {detail.next_station.code}?", f"Which platform for {detail.train_no} at {detail.next_station.code}?"))
        qrs.append(("Full route", f"Show schedule of {detail.train_no}"))

        return BotReply(
            text_key="live_status_running",
            template_vars=common_vars,
            quick_replies=qrs,
            card=card,
            data_age_seconds=age_sec,
        )
