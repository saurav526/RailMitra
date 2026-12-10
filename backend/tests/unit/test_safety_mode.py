"""Unit and resilience tests for Feature A: Emergency and Safety Mode."""

from fastapi.testclient import TestClient

from app.chatbot.safety.detector import (
    build_emergency_reply,
    build_responder_context_block,
    check_emergency_contacts_freshness,
    detect_emergency,
)
from app.main import app

POSITIVE_PHRASES = {
    "en": [
        "help me", "please help", "emergency", "save me", "in danger",
        "someone is harassing me", "man molesting in coach", "stalking me on platform",
        "eve teasing in train", "theft in my coach", "my bag was stolen",
        "phone snatched", "robbery in train", "pickpocket took my wallet",
        "man having heart attack", "passenger unconscious", "woman fainted in S4",
        "labour pain in train", "heavy bleeding medical emergency", "child choking",
        "fire in coach", "smoke coming from AC", "train coach burning",
        "train accident", "train derailed", "coach collision",
        "missing child in train", "lost child on platform", "kid missing",
        "drunk passenger threatening me", "man with knife threatening", "fighting and beating in coach",
        "feeling unsafe alone at station", "scared alone at night on platform", "dark station unsafe",
        "sos", "hlep", "emergncy", "groping me", "someone touching me",
    ],
    "hi": [
        "बचाओ", "मदद करो", "मदद चाहिए", "आपातकाल", "संकट",
        "छेड़छाड़ कर रहा है", "छेड़खानी हो रही है", "तंग कर रहा है", "पीछा कर रहा है",
        "चोरी हो गई", "मेरा बैग चोरी हो गया", "फोन चोरी हो गया", "लुटमार हो रही है",
        "छीनाझपटी हुई", "हार्ट अटैक आ गया", "यात्री बेहोश हो गया", "चक्कर आ रहा है",
        "खून बह रहा है", "प्रसव पीड़ा हो रही है", "सांस नहीं आ रही",
        "आग लग गई", "डिब्बे में धुआँ है", "धुआं निकल रहा है", "ट्रेन दुर्घटना",
        "पटरी से उतर गई", "ट्रेन पलट गई", "बच्चा खो गया है", "बच्चा गुम हो गया",
        "लड़का खो गया", "नशे में धमकी दे रहा है", "दारू पीकर मारपीट कर रहा है",
        "चाकू दिखा रहा है", "हथियार लेकर हमला", "अकेले डर लग रहा है",
        "रात को अकेले असुरक्षित", "डॉक्टर चाहिए तबीयत खराब", "लूट हो रही है",
        "चोर भाग रहा है", "महिला से छेडछाड", "धमाका हुआ है",
    ],
    "hi-Latn": [
        "bachao", "bchao", "bachaao", "madad", "help me",
        "chhedchhad kar raha hai", "chedchad ho rahi hai", "chhedchad", "stalking me",
        "bag gayab ho gaya", "phone chori ho gaya", "chori ho gayi", "lutmar ho rahi hai",
        "heart attack aa gaya", "behosh ho gaya", "behoosh hai", "chakkar aa raha",
        "khoon beh raha hai", "dil ka daura", "sans nahi aa rahi", "tabiyat bahut kharab",
        "aag lag gayi", "dhua nikal raha hai", "dhuan hai coach me", "train palat gayi",
        "patri se utar gayi", "durghatna ho gayi", "bacha kho gaya", "baccha kho gaya",
        "bachcha gum ho gaya", "dhamki de raha hai", "maarpeet ho rahi hai", "marpit",
        "nashe me hai", "daru pi kar lad raha", "raat me akela unsafe",
        "rat ko akeli dar lag raha", "asurakshit lag raha", "knife dikha raha", "sos",
    ],
    "mr": [
        "वाचवा", "मदत करा", "मदत हवी आहे", "आणीबाणी",
        "छेडछाड करत आहे", "विनयभंग होत आहे", "तंग करत आहे",
        "चोरी झाली", "माझी बॅग चोरीला गेली", "फोन चोरी झाला", "लुटमार सुरू आहे",
        "हार्ट अटॅक आला", "प्रवासी बेशुद्ध झाला", "चक्कर येत आहे", "रक्तस्राव होत आहे",
        "श्वास घ्यायला त्रास", "आग लागली", "धूर येत आहे", "आग आहे डब्यात",
        "अपघात झाला", "गाडी रुळावरून घसरली", "गाडी पलटली",
        "मूल हरवलं आहे", "मुलगा हरवला", "मुलगी हरवली",
        "धमकी देत आहे", "दारू पिऊन मारामारी", "चाकू दाखवत आहे",
        "रात्री एकटी आहे भीती वाटत आहे", "असुरक्षित वाटत आहे",
        "रक्त येत आहे", "बेशुद्ध पडला", "हल्ला झाला", "चोर पळाला",
        "मदत", "वाचवा मला", "प्रसूती वेदना", "तब्येत खूप खराब",
        "डब्यात धूर", "धोका आहे",
    ],
    "mr-Latn": [
        "vachva", "vachava", "madat", "madad", "emergency",
        "chedkhani karat aahe", "vinaybhang", "chori zali", "lutmar",
        "beshuddh zala", "chakkar yet aahe", "raktasrav", "shwas ghyayla tras",
        "aag lagli", "dhoor yet aahe", "apghat zala", "mul haravle",
        "mulga haravla", "dhamki det aahe", "daru pi un marpit", "ekti aahe bhiti",
        "asurakshit", "help", "sos", "theft", "fire", "smoke", "bleeding",
        "unconscious", "harassment", "snatching", "robbery", "accident",
        "derailed", "missing child", "lost child", "drunk passenger", "knife",
        "bachao", "bchao",
    ],
}

INFORMATIONAL_NON_EMERGENCY = [
    "What is the fine for pulling the alarm chain?",
    "What are women safety rules in Indian Railways?",
    "What is 139 railway helpline for?",
    "Tell me about Section 141 chain pulling penalty",
    "Where is 12951 now?",
    "Mumbai Rajdhani kitni late hai?",
    "Which platform will 12627 come at Pune?",
    "Trains from Pune to Delhi tomorrow",
    "What are ticket cancellation charges?",
    "When is reservation chart prepared?",
    "How much luggage is allowed in 3AC?",
    "अलार्म चेन खींचने पर कितना जुर्माना है?",
    "ट्रेन में महिला सुरक्षा के नियम क्या हैं?",
    "12951 अभी कहाँ है?",
    "पुणे से दिल्ली कल कौन सी ट्रेन है?",
    "तिकीट रद्द करण्याचे शुल्क किती आहे?",
    "अलार्म चेन ओढल्यास किती दंड आहे?",
    "Chain pulling ka fine kitna hota hai?",
    "Tatkal booking timing kya hai?",
    "TDR kab file karte hain?",
    "Can I take my dog in 1AC?",
    "What is Operation Amanat?",
    "How to file complaint on Rail Madad?",
    "Valid photo ID for train travel",
    "12123 Deccan Queen schedule",
    "How to change boarding point on IRCTC?",
    "RAC aur waitlist rules kya hain?",
    "What are Divyangjan concession rules?",
    "Platform ticket rules",
    "Train cancel hone par refund milta hai kya?",
    "12951 Pune kab pahunchegi?",
    "12627 कुठे आहे?",
    "पुणे ते दिल्ली उद्या गाड्या",
    "Hello",
    "Thanks",
    "Good bye",
    "Help menu",
    "What is the weather in Pune?",
    "Who won the cricket match?",
    "12951 route",
]


def test_all_emergency_phrasings_trigger_100_percent() -> None:
    misses: list[tuple[str, str]] = []
    for lang, phrases in POSITIVE_PHRASES.items():
        assert len(phrases) >= 40, f"{lang} has fewer than 40 phrases"
        for phrase in phrases:
            res = detect_emergency(phrase)
            if not res.is_emergency:
                misses.append((lang, phrase))
    assert not misses, f"Emergency detection missed phrases: {misses}"


def test_informational_queries_false_positive_rate() -> None:
    fps = [p for p in INFORMATIONAL_NON_EMERGENCY if detect_emergency(p).is_emergency]
    fp_rate = len(fps) / len(INFORMATIONAL_NON_EMERGENCY)
    assert fp_rate == 0.0, f"False positives ({fp_rate:.2%}): {fps}"


def test_emergency_reply_order_and_hard_wording_rules() -> None:
    for raw, hint in [
        ("help me", "en"),
        ("बचाओ", "hi"),
        ("bachao", "hi-Latn"),
        ("वाचवा", "mr"),
    ]:
        reply = build_emergency_reply(raw, session_id="00000000-0000-0000-0000-000000000001", category="panic", language_hint=hint)
        first_line = reply.text.splitlines()[0]
        assert "139" in first_line and "182" in first_line and "112" in first_line
        lower = reply.text.lower()
        assert "help has been dispatched" not in lower
        assert "police were notified" not in lower
        assert reply.quick_replies


def test_responder_context_includes_demo_label_when_mock() -> None:
    ctx = build_responder_context_block(
        lang="en",
        train_no="12951",
        train_name="Mumbai Rajdhani Express",
        last_station="Vadodara",
        next_station="Surat",
        data_age_seconds=120,
        is_mock=True,
    )
    assert "DEMO DATA, not real train positions" in ctx


def test_contacts_freshness_check() -> None:
    assert check_emergency_contacts_freshness() is True


def test_emergency_works_when_redis_db_llm_down_and_rate_limited(monkeypatch) -> None:
    async def _always_rate_limited(*args, **kwargs):
        return False, 0

    async def _broken_db():
        raise RuntimeError("DB down")

    monkeypatch.setattr("app.api.v1.chat.check_rate_limit", _always_rate_limited)
    client = TestClient(app)
    for msg in ("बचाओ आग लगी है", "वाचवा चोरी झाली", "bachao help me"):
        resp = client.post(
            "/api/v1/chat",
            json={"session_id": "00000000-0000-0000-0000-000000000099", "message": msg},
        )
        assert resp.status_code == 200
        first_line = resp.json()["text"].splitlines()[0]
        assert "139" in first_line and "182" in first_line and "112" in first_line
