"""Handler for platform_info intent."""

from app.chatbot.dialogue.state_manager import DialogueState
from app.chatbot.handlers.base import BaseHandler, BotReply, HandlerContext, age_minutes
from app.chatbot.nlu.entity_extractor import ExtractedEntities
from app.services.train_service import (
    LiveDataUnavailableError,
    TrainNotFoundError,
    get_live_status_service,
)


class PlatformInfoHandler(BaseHandler):
    """Report expected platform if known; never guess when unannounced."""

    async def handle(
        self,
        entities: ExtractedEntities,
        state: DialogueState,
        ctx: HandlerContext,
    ) -> BotReply:
        train_no = entities.train_number or state.last_train
        station_code = (
            entities.at_station
            or entities.to_station
            or entities.from_station
            or state.last_station
        )
        if not train_no:
            return BotReply(text_key="ask_train_number")
        if not station_code:
            return BotReply(text_key="ask_station")

        try:
            detail, _, age_sec = await get_live_status_service(
                ctx.db, ctx.cache, ctx.chain, train_no, target_date=entities.travel_date
            )
        except TrainNotFoundError:
            return BotReply(text_key="train_not_found", template_vars={"train_no": train_no})
        except LiveDataUnavailableError:
            return BotReply(text_key="provider_unavailable", template_vars={"train_no": train_no})

        ev = next((s for s in detail.stations if s.station_code == station_code), None)
        if ev is None:
            nearby = [f"{s.station_name or s.station_code} ({s.station_code})" for s in detail.stations[:4]]
            return BotReply(
                text_key="station_not_on_route",
                template_vars={
                    "train_no": detail.train_no,
                    "train_name": detail.train_name,
                    "station_code": station_code,
                    "nearest_stops": ", ".join(nearby),
                },
                data_age_seconds=age_sec,
            )

        if not ev.platform:
            return BotReply(
                text_key="platform_unknown",
                template_vars={
                    "train_no": detail.train_no,
                    "train_name": detail.train_name,
                    "station_name": ev.station_name or station_code,
                    "station_code": station_code,
                },
                data_age_seconds=age_sec,
            )

        return BotReply(
            text_key="platform_known",
            template_vars={
                "train_no": detail.train_no,
                "train_name": detail.train_name,
                "station_name": ev.station_name or station_code,
                "station_code": station_code,
                "platform": ev.platform,
                "expected_time": ev.expected_arrival or ev.expected_departure,
                "updated_min_ago": age_minutes(age_sec),
                "is_stale": detail.is_stale,
            },
            data_age_seconds=age_sec,
        )
