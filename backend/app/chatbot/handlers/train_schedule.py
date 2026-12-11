"""Handler for train_schedule intent."""

from datetime import datetime, time

from app.chatbot.dialogue.state_manager import DialogueState
from app.chatbot.handlers.base import BaseHandler, BotReply, HandlerContext
from app.chatbot.nlu.entity_extractor import ExtractedEntities
from app.services.train_service import get_train_route
from app.utils.time_utils import format_runs_on


def _fmt_time(t: time | None) -> str:
    if t is None:
        return "--"
    return datetime.combine(datetime.today(), t).strftime("%I:%M %p").lstrip("0")


class TrainScheduleHandler(BaseHandler):
    """Return scheduled stops (first 8) for a train."""

    async def handle(
        self,
        entities: ExtractedEntities,
        state: DialogueState,
        ctx: HandlerContext,
    ) -> BotReply:
        train_no = entities.train_number or state.last_train
        if not train_no:
            return BotReply(text_key="ask_train_number")

        route = await get_train_route(ctx.db, train_no)
        if route is None:
            return BotReply(text_key="train_not_found", template_vars={"train_no": train_no})

        stops = [
            {
                "code": s.station_code,
                "name": s.station_name,
                "arr": _fmt_time(s.arrival_time),
                "dep": _fmt_time(s.departure_time),
                "day": s.day_offset + 1,
            }
            for s in route.stops[:8]
        ]
        return BotReply(
            text_key="train_schedule",
            template_vars={
                "train_no": route.train.number,
                "train_name": route.train.name,
                "runs_on": format_runs_on(route.train.runs_on),
                "total_stops": len(route.stops),
                "stops": stops,
                "has_more": len(route.stops) > 8,
            },
            quick_replies=[("Live status", f"Where is {route.train.number} now?")],
        )
