"""Unit tests for Feature F: Rules and Rights Knowledge Base."""

import asyncio
from datetime import date, timedelta
from unittest.mock import AsyncMock

from app.chatbot.kb.retriever import KBEntry, KBRetriever, load_kb_entries
from app.chatbot.responses.builder import ResponseBuilder

LABELLED_KB_QUERIES = [
    ("What are ticket cancellation charges?", "cancellation_refund"),
    ("When can I file a TDR?", "tdr_filing"),
    ("Do I get full refund if train is cancelled?", "cancelled_train_refund"),
    ("What happens to waitlisted e-ticket after chart preparation?", "waitlist_rac_chart"),
    ("When is reservation chart prepared?", "chart_preparation_timing"),
    ("How to change boarding point on IRCTC?", "boarding_point_change"),
    ("What are Tatkal booking timings?", "tatkal_rules"),
    ("How much free luggage is allowed in 3AC?", "luggage_allowance"),
    ("Divyangjan concession rules in railways", "concessions"),
    ("Which photo ID cards are valid for train travel?", "valid_id_requirements"),
    ("How to report lost luggage Operation Amanat?", "lost_and_found"),
    ("How to file a complaint on Rail Madad?", "rail_madad_complaint"),
    ("What is the fine for pulling the alarm chain Section 141?", "alarm_chain_misuse"),
    ("Can I carry my pet dog in train 1AC?", "travelling_with_pets"),
    ("टिकट रद्द करने का शुल्क कितना है?", "cancellation_refund"),
    ("ट्रेन 3 घंटे लेट होने पर TDR कब फाइल करें?", "tdr_filing"),
    ("ट्रेन रद्द होने पर पूरा रिफंड मिलता है क्या?", "cancelled_train_refund"),
    ("चार्ट बनने के बाद वेटिंग टिकट का क्या होता है?", "waitlist_rac_chart"),
    ("तत्काल बुकिंग का समय क्या है?", "tatkal_rules"),
    ("3AC में कितना सामान मुफ्त ले जा सकते हैं?", "luggage_allowance"),
    ("दिव्यांगजन छूट के नियम क्या हैं?", "concessions"),
    ("ट्रेन में कौन सा पहचान पत्र मान्य है?", "valid_id_requirements"),
    ("अलार्म चेन खींचने पर कितना जुर्माना है?", "alarm_chain_misuse"),
    ("ट्रेन में पालतू कुत्ता ले जाने के नियम", "travelling_with_pets"),
    ("Ticket cancel karne par kitna charge lagta hai?", "cancellation_refund"),
    ("Tatkal booking timing kya hai?", "tatkal_rules"),
    ("Chain pulling ka fine kitna hota hai?", "alarm_chain_misuse"),
    ("तिकीट रद्द करण्याचे शुल्क किती आहे?", "cancellation_refund"),
    ("तत्काळ बुकिंगची वेळ काय आहे?", "tatkal_rules"),
    ("अकारण अलार्म चेन ओढल्यास किती दंड आहे?", "alarm_chain_misuse"),
    ("गाडीत पाळीव कुत्रा नेता येतो का?", "travelling_with_pets"),
]


def test_draft_never_served_in_production_and_stale_never_served() -> None:
    entries = load_kb_entries()
    assert len(entries) >= 16
    retriever = KBRetriever(entries)

    # All shipped entries start as status=draft -> 0 eligible in production
    assert retriever.eligible_entries(app_env="production") == []

    # Stale entry is never served even in development
    old_date = (date.today() - timedelta(days=120)).isoformat()
    stale_entry = KBEntry(
        id="stale_test",
        topic="Stale rule",
        title="Stale rule",
        body_en="Old body",
        body_hi="",
        body_hi_latn="",
        body_mr="",
        source_title="IRCTC",
        source_url="https://www.irctc.co.in",
        retrieved_on=old_date,
        last_verified=old_date,
        verified_by="tester",
        status="verified",
        review_after_days=90,
        tags=["stale"],
        applies_to=["all_trains"],
    )
    stale_retriever = KBRetriever([stale_entry])
    assert stale_retriever.eligible_entries(app_env="development") == []
    assert stale_retriever.eligible_entries(app_env="production") == []


def test_multilingual_kb_retrieval_accuracy() -> None:
    retriever = KBRetriever()
    hits = 0
    for query, expected_id in LABELLED_KB_QUERIES:
        entry, _ = retriever.search_bm25(query, app_env="development")
        if entry is not None and entry.id == expected_id:
            hits += 1
    assert hits >= 28, f"Expected >=28/31 KB hits, got {hits}/{len(LABELLED_KB_QUERIES)}"


def test_kb_answer_always_includes_source_and_date() -> None:
    builder = ResponseBuilder()
    for lang in ("en", "hi", "hi-Latn", "mr"):
        rendered = builder.render(
            "kb_answer",
            variables={
                "kb_title": "Tatkal Rules",
                "kb_body": "AC opens at 10 AM.",
                "source_title": "IRCTC Tatkal Guidelines",
                "last_verified": "2026-12-10",
                "source_url": "https://www.irctc.co.in",
                "is_draft": True,
            },
            language=lang,
        )
        assert "IRCTC Tatkal Guidelines" in rendered
        assert "2026-12-10" in rendered
        assert "https://www.irctc.co.in" in rendered


def test_hallucinated_topic_id_from_llm_is_rejected() -> None:
    retriever = KBRetriever()
    mock_llm = AsyncMock()
    mock_llm.is_configured = lambda: True
    mock_llm.generate = AsyncMock(return_value='{"topic_id": "invented_fake_rule_999"}')

    entry, used_llm = asyncio.run(
        retriever.retrieve(
            "totally obscure unmatched question xyzzy",
            app_env="development",
            llm_client=mock_llm,
        )
    )
    assert entry is None
    assert used_llm is False
