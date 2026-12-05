"""Rule-based dialogue fallback and consecutive-failure escalation."""

from app.chatbot.dialogue.state_manager import DialogueState


def build_fallback_reply(state: DialogueState) -> tuple[str, list[tuple[str, str]]]:
    """Return (template_key, quick_replies). After 2 failures, escalate to help menu."""
    state.consecutive_failures += 1
    if state.consecutive_failures >= 2:
        return "fallback_help_menu", [
            ("Where is 12951 now?", "Where is 12951 now?"),
            ("Trains Pune to Delhi", "Trains from Pune to Delhi tomorrow"),
            ("Help", "help"),
        ]
    return "fallback_clarify", [
        ("Where is 12951?", "Where is 12951 now?"),
        ("12124 delay", "How late is 12124?"),
        ("Pune to Delhi trains", "Trains from Pune to Delhi tomorrow"),
    ]
