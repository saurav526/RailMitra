"""Stub handler for PNR status (points to official IRCTC; never fakes data)."""

from app.chatbot.dialogue.state_manager import DialogueState
from app.chatbot.handlers.base import BaseHandler, BotReply, HandlerContext
from app.chatbot.nlu.entity_extractor import ExtractedEntities
from app.utils.pii import hash_pnr


class PNRStatusHandler(BaseHandler):
    """Stub handler explaining PNR lookup is coming soon and linking to IRCTC."""

    async def handle(
        self,
        entities: ExtractedEntities,
        state: DialogueState,
        ctx: HandlerContext,
    ) -> BotReply:
        pnr_ref = hash_pnr(entities.pnr) if entities.pnr else None
        return BotReply(
            text_key="pnr_stub",
            template_vars={"has_pnr": bool(entities.pnr), "pnr_hash": pnr_ref},
            quick_replies=[("Live train status", "Where is 12951 now?")],
        )
