"""Handler for arrival_time and departure_time intents."""

from app.chatbot.dialogue.state_manager import DialogueState
from app.chatbot.handlers.base import BaseHandler, BotReply, HandlerContext, age_minutes
from app.chatbot.nlu.entity_extractor import ExtractedEntities
from app.services.train_service import (
    LiveDataUnavailableError,
    TrainNotFoundError,
    get_live_status_service,
)


class ArrivalDepartureHandler(BaseHandler):
    """Answer arrival or departure ETA for a specific train and station."""

    def __init__(self, mode: str = "arrival") -> None:
        self.mode = mode  # "arrival" | "departure"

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

        if detail.status == "cancelled":
            return BotReply(
                text_key="live_status_cancelled",
                template_vars={"train_no": detail.train_no, "train_name": detail.train_name},
                data_age_seconds=age_sec,
            )

        target_event = next((ev for ev in detail.stations if ev.station_code == station_code), None)
        if target_event is None:
            nearby = [f"{ev.station_name or ev.station_code} ({ev.station_code})" for ev in detail.stations[:4]]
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

        is_dep = self.mode == "departure"
        expected_dt = target_event.expected_departure if is_dep else (target_event.expected_arrival or target_event.expected_departure)
        sched_dt = target_event.scheduled_departure if is_dep else (target_event.scheduled_arrival or target_event.scheduled_departure)

        return BotReply(
            text_key="station_eta_departed" if target_event.has_departed else "station_eta",
            template_vars={
                "train_no": detail.train_no,
                "train_name": detail.train_name,
                "station_name": target_event.station_name or station_code,
                "station_code": station_code,
                "mode": self.mode,
                "expected_time": expected_dt,
                "scheduled_time": sched_dt,
                "delay_minutes": target_event.delay_minutes,
                "platform": target_event.platform,
                "updated_min_ago": age_minutes(age_sec),
                "is_stale": detail.is_stale,
            },
            data_age_seconds=age_sec,
        )
