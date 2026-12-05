"""Static smalltalk handler (greeting, thanks, goodbye, help, out_of_scope)."""

from app.chatbot.dialogue.state_manager import DialogueState
from app.chatbot.handlers.base import BaseHandler, BotReply, HandlerContext
from app.chatbot.nlu.entity_extractor import ExtractedEntities


class SmalltalkHandler(BaseHandler):
    """Handle greeting, thanks, goodbye, help, and out_of_scope intents."""

    def __init__(self, intent: str) -> None:
        self.intent = intent

    async def handle(
        self,
        entities: ExtractedEntities,
        state: DialogueState,
        ctx: HandlerContext,
    ) -> BotReply:
        if self.intent == "greeting":
            return BotReply(
                text_key="greeting",
                quick_replies=[
                    ("Where is 12951?", "Where is 12951 now?"),
                    ("Pune to Delhi trains", "Trains from Pune to Delhi tomorrow"),
                    ("Help", "help"),
                ],
            )
        if self.intent == "thanks":
            return BotReply(text_key="thanks")
        if self.intent == "goodbye":
            return BotReply(text_key="goodbye")
        if self.intent == "help":
            return BotReply(
                text_key="help",
                quick_replies=[
                    ("Where is 12951 now?", "Where is 12951 now?"),
                    ("Mumbai Rajdhani delay", "Mumbai Rajdhani kitni late hai?"),
                    ("12627 platform at Pune", "Which platform will 12627 come at Pune?"),
                ],
            )
        return BotReply(
            text_key="out_of_scope",
            quick_replies=[
                ("Where is 12951 now?", "Where is 12951 now?"),
                ("Help", "help"),
            ],
        )
