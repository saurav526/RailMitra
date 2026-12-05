"""Handler for trains_between intent."""

from datetime import datetime, time

from app.chatbot.dialogue.state_manager import DialogueState
from app.chatbot.handlers.base import BaseHandler, BotReply, HandlerContext
from app.chatbot.nlu.entity_extractor import ExtractedEntities
from app.services.train_service import get_trains_between


def _fmt_time(t: time | None) -> str:
    if t is None:
        return "--"
    return datetime.combine(datetime.today(), t).strftime("%I:%M %p").lstrip("0")


class TrainsBetweenHandler(BaseHandler):
    """Find top 5 direct trains between two stations and offer live-status quick replies."""

    async def handle(
        self,
        entities: ExtractedEntities,
        state: DialogueState,
        ctx: HandlerContext,
    ) -> BotReply:
        from_stn = entities.from_station or state.last_from_station
        to_stn = entities.to_station or state.last_to_station
        if not from_stn:
            return BotReply(text_key="ask_from_station")
        if not to_stn:
            return BotReply(text_key="ask_to_station")

        items = await get_trains_between(
            ctx.db, from_stn, to_stn, travel_date=entities.travel_date
        )
        if not items:
            return BotReply(
                text_key="trains_between_empty",
                template_vars={
                    "from_code": from_stn,
                    "to_code": to_stn,
                    "date_str": entities.travel_date.strftime("%d %b %Y")
                    if entities.travel_date
                    else "any day",
                },
            )

        top = items[:5]
        formatted_trains = [
            {
                "number": item.train.number,
                "name": item.train.name,
                "type": item.train.type,
                "departure": _fmt_time(item.departure_time),
                "arrival": _fmt_time(item.arrival_time),
                "distance_km": int(item.distance_km),
            }
            for item in top
        ]
        qrs = [(f"Status {item.train.number}", f"Where is {item.train.number} now?") for item in top[:3]]

        return BotReply(
            text_key="trains_between_found",
            template_vars={
                "from_code": from_stn,
                "to_code": to_stn,
                "date_str": entities.travel_date.strftime("%d %b %Y")
                if entities.travel_date
                else "all days",
                "total_count": len(items),
                "trains": formatted_trains,
            },
            quick_replies=qrs,
        )
