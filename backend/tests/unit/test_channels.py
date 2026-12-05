"""Unit tests for channel adapters, card-to-text formatting, SMS cap, and phone privacy."""

from app.channels.base import adapt_reply_for_channel, format_card_as_text
from app.channels.sms import SMSChannel
from app.channels.telegram import TelegramChannel
from app.channels.whatsapp import WhatsAppChannel, decrypt_phone, encrypt_phone, hash_phone
from app.schemas.chat import ChatReply, QuickReply


def test_card_to_text_and_channel_adapters() -> None:
    card = {
        "train_no": "12951",
        "train_name": "मुंबई राजधानी एक्सप्रेस",
        "status": "running",
        "delay_minutes": 20,
        "progress_percent": 45,
        "last_crossed_station": {"code": "BRC", "name": "वडोदरा"},
        "next_station": {"code": "RTM", "name": "रतलाम"},
        "expected_platform": "4",
        "is_stale": False,
    }
    plain = format_card_as_text(card, markdown=False)
    assert "12951 मुंबई राजधानी एक्सप्रेस" in plain
    assert "PF 4" in plain

    reply = ChatReply(
        text="🚆 गाड़ी 12951 चल रही है।",
        quick_replies=[
            QuickReply(label="Option 1", payload="1"),
            QuickReply(label="Option 2", payload="2"),
            QuickReply(label="Option 3", payload="3"),
            QuickReply(label="Option 4", payload="4"),
        ],
        card=card,
        session_id="s1",
        intent="live_status",
        confidence=0.95,
        language="hi",
        script="Deva",
    )

    wa_msg = adapt_reply_for_channel(reply, WhatsAppChannel.capabilities)
    assert len(wa_msg.buttons) == 3  # WhatsApp max 3 buttons
    assert "मुंबई राजधानी" in wa_msg.text

    tg_msg = adapt_reply_for_channel(reply, TelegramChannel.capabilities)
    assert len(tg_msg.buttons) == 4

    sms_msg = adapt_reply_for_channel(reply, SMSChannel.capabilities)
    assert len(sms_msg.text) <= 160
    assert sms_msg.buttons == []


def test_phone_hashing_and_encryption_roundtrip() -> None:
    phone = "+919876543210"
    h1 = hash_phone(phone, salt="salt1")
    h2 = hash_phone(phone, salt="salt2")
    assert h1 != h2 and phone not in h1

    token = encrypt_phone(phone, key="secret-key-v1")
    assert phone not in token
    assert decrypt_phone(token, key="secret-key-v1") == phone

    try:
        decrypt_phone(token, key="wrong-key")
        raise AssertionError("Expected ValueError on wrong key")
    except ValueError:
        pass
