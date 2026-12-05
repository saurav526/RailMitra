"""Stub handler for seat availability (points to official IRCTC; never fakes data)."""

from app.chatbot.dialogue.state_manager import DialogueState
from app.chatbot.handlers.base import BaseHandler, BotReply, HandlerContext
from app.chatbot.nlu.entity_extractor import ExtractedEntities


class SeatAvailabilityHandler(BaseHandler):
    """Stub handler explaining seat availability is coming soon and linking to IRCTC."""

    async def handle(
        self,
        entities: ExtractedEntities,
        state: DialogueState,
        ctx: HandlerContext,
    ) -> BotReply:
        return BotReply(
            text_key="seat_stub",
            template_vars={"train_no": entities.train_number or state.last_train},
            quick_replies=[("Trains Pune to Delhi", "Trains from Pune to Delhi tomorrow")],
        )
