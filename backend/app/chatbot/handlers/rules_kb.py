"""Handler for Indian Railways rules & rights Knowledge Base queries (Feature F)."""

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select

from app.chatbot.dialogue.state_manager import DialogueState
from app.chatbot.handlers.base import BaseHandler, BotReply, HandlerContext
from app.chatbot.kb.retriever import KBRetriever
from app.chatbot.nlu.entity_extractor import ExtractedEntities
from app.models.kb_gap import KBGap
from app.utils.logger import get_logger

logger = get_logger(__name__)


async def record_kb_gap(db: Any, masked_query: str, language: str) -> None:
    """Increment hit_count for an unanswered KB question (best-effort)."""
    cleaned = masked_query.strip()[:300]
    if not cleaned or db is None:
        return
    try:
        existing = await db.scalar(select(KBGap).where(KBGap.query_text == cleaned))
        if existing is not None:
            existing.hit_count += 1
            existing.last_asked_at = datetime.now(timezone.utc)
        else:
            db.add(
                KBGap(
                    query_text=cleaned,
                    language=language[:16],
                    hit_count=1,
                    last_asked_at=datetime.now(timezone.utc),
                )
            )
        await db.commit()
    except Exception as exc:
        logger.warning("Failed to record KB gap: %s", exc)


class RulesKBHandler(BaseHandler):
    """Answers rules_question intent strictly from verified/draft YAML KB entries."""

    def __init__(self, retriever: KBRetriever | None = None) -> None:
        self.retriever = retriever or KBRetriever()

    async def handle(
        self,
        entities: ExtractedEntities,
        state: DialogueState,
        context: HandlerContext,
    ) -> BotReply:
        masked_query = str(getattr(context, "masked_text", "") or "")
        reply_lang = str(getattr(context, "reply_lang", "en") or "en")
        db = getattr(context, "db", None)
        llm_client = getattr(context, "llm_client", None)

        entry, _used_llm = await self.retriever.retrieve(
            masked_query,
            llm_client=llm_client,
        )
        if entry is None:
            await record_kb_gap(db, masked_query, reply_lang)
            return BotReply(
                text_key="kb_no_match",
                template_vars={},
                quick_replies=[
                    ("Cancellation rules", "What are ticket cancellation charges?"),
                    ("TDR filing", "When can I file a TDR?"),
                    ("Tatkal rules", "What are Tatkal booking timings?"),
                ],
            )

        body = entry.body_for_lang(reply_lang)
        return BotReply(
            text_key="kb_answer",
            template_vars={
                "kb_title": entry.title,
                "kb_body": body,
                "source_title": entry.source_title,
                "last_verified": entry.last_verified,
                "source_url": entry.source_url,
                "is_draft": entry.status != "verified",
            },
            quick_replies=[
                ("TDR rules", "When can I file a TDR?"),
                ("Luggage limit", "How much luggage is allowed in 3AC?"),
            ],
        )
