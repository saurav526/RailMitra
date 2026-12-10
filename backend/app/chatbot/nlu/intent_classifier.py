"""Two-stage intent classifier: high-precision rules + calibrated scikit-learn model."""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import joblib

from app.config import get_settings
from app.utils.logger import get_logger

logger = get_logger(__name__)

ConfidenceBand = Literal["HIGH", "MEDIUM", "LOW"]

_DEFAULT_MODEL_PATH = Path(__file__).resolve().parent / "models" / "intent_classifier.joblib"

_RULE_PATTERNS: list[tuple[str, re.Pattern[str], float]] = [
    ("greeting", re.compile(r"^\s*(hi+|hello+|hey+|namaste|namaskar|good\s+(morning|evening|afternoon))\b[!.\s]*$", re.I), 0.96),
    ("thanks", re.compile(r"^\s*(thanks?|thank\s+you|thx|ty|shukriya|dhanyawad|tysm)\b[!.\s]*$", re.I), 0.96),
    ("goodbye", re.compile(r"^\s*(bye+|goodbye|good\s*bye|alvida|see\s+you|cya|exit|quit)\b[!.\s]*$", re.I), 0.96),
    ("help", re.compile(r"^\s*(help|menu|options|commands|what\s+can\s+you\s+do|how\s+to\s+use)\b[?!.\s]*$", re.I), 0.94),
    ("rules_question", re.compile(r"\b(rules?|policy|guidelines?|refund|tdr|charges?|fee|fine|penalty|section\s*141|luggage|baggage|concession|divyangjan|valid\s*id|photo\s*id|platform\s*ticket|lost\s+and\s+found|amanat|rail\s*madad|complaint|grievance|pets?|dog\s+box|chart\s+prepar|boarding\s+point|tatkal\s+(timing|window|rule|refund)|chain\s+pull|niyam|kayda|jurmana)\b|नियम|जुर्माना|दंड|रिफंड|टीडीआर|सामान|पहचान\s*पत्र|शिकायत|तक्रार|परतावा", re.I), 0.94),
    ("pnr_status", re.compile(r"\b(pnr|\[PNR\]|waitlist|rac\s+status)\b|पीएनआर", re.I), 0.95),
    ("seat_availability", re.compile(r"\b(seat\s+availab|seats?\s+left|berth\s+availab|tatkal|vacancy|seat\s+khali|ticket\s+availab)\b|सीट\s+उपलब्ध", re.I), 0.93),
    ("cancellations", re.compile(r"\b(cancell?ed|cancellation|radd)\b|रद्द|कॅन्सल|कैंसल", re.I), 0.93),
    ("platform_info", re.compile(r"\b(which\s+platform|platform\s+(no|number|info|at|for)|which\s+pf|\bpf\s+(no|number|for))\b|प्लेटफॉर्म|प्लॅटफॉर्म|फलाट", re.I), 0.94),
    ("trains_between", re.compile(r"\btrains?\s+(from|between)\b", re.I), 0.92),
    ("train_schedule", re.compile(r"\b(schedule|timetable|time\s+table|all\s+stops|halts|stop\s+list)\b|टाइम\s*टेबल|वेळापत्रक", re.I), 0.92),
    ("delay_info", re.compile(r"\b(how\s+late|kitni\s+late|running\s+late|on\s+time|delayed|delay\s+of|delay\s+info)\b|कितनी\s+लेट|किती\s+उशिर|किती\s+उशीर", re.I), 0.92),
    ("departure_time", re.compile(r"\b(depart|departure|leaving\s+time|start\s+time)\b|कब\s+निकलेगी|कब\s+छूटेगी|कधी\s+सुटेल", re.I), 0.90),
    ("arrival_time", re.compile(r"\b(when\s+will\b.*\b(reach|arrive)|eta\b|arrival\s+time|reach\s+time|expected\s+arrival)\b|कब\s+पहुंचेगी|कब\s+पहुँचेगी|कधी\s+पोहोचेल", re.I), 0.91),
    ("live_status", re.compile(r"^\s*\d{5}\s*\?*\s*$|\b(where\s+is|live\s+status|running\s+status|current\s+location|track\s+train)\b|कहाँ\s+है|कुठे\s+आहे", re.I), 0.92),
]


@dataclass
class IntentPrediction:
    """Intent classification result with confidence band."""

    intent: str
    confidence: float
    band: ConfidenceBand
    source: Literal["rules", "ml"]


class IntentClassifier:
    """Loads the scikit-learn pipeline once and classifies normalized text."""

    def __init__(self, model_path: Path | None = None) -> None:
        settings = get_settings()
        if model_path is not None:
            self.model_path = model_path
        elif settings.NLU_MODEL_DIR:
            self.model_path = Path(settings.NLU_MODEL_DIR) / "intent_classifier.joblib"
        else:
            self.model_path = _DEFAULT_MODEL_PATH

        self._pipeline: Any | None = None
        self._load_model()

    def _load_model(self) -> None:
        if not self.model_path.exists():
            logger.warning(
                "Intent model artifact not found at %s; running in rules-only mode.",
                self.model_path,
            )
            self._pipeline = None
            return
        try:
            self._pipeline = joblib.load(self.model_path)
            logger.info("Loaded intent classifier artifact from %s", self.model_path)
        except Exception as exc:
            logger.warning("Failed to load intent model (%s); falling back to rules-only.", exc)
            self._pipeline = None

    def _band(self, confidence: float) -> ConfidenceBand:
        settings = get_settings()
        if confidence >= settings.NLU_HIGH_CONFIDENCE:
            return "HIGH"
        if confidence >= settings.NLU_MEDIUM_CONFIDENCE:
            return "MEDIUM"
        return "LOW"

    def predict(self, normalized_text: str) -> IntentPrediction:
        """Classify normalized English/Hinglish text via rules first, then ML."""
        text = normalized_text.strip()
        if not text:
            return IntentPrediction(intent="out_of_scope", confidence=0.0, band="LOW", source="rules")

        # Stage 1: High-precision rules
        for intent, pattern, conf in _RULE_PATTERNS:
            if pattern.search(text):
                return IntentPrediction(
                    intent=intent,
                    confidence=conf,
                    band=self._band(conf),
                    source="rules",
                )

        # Stage 2: Calibrated scikit-learn pipeline
        if self._pipeline is not None:
            probs = self._pipeline.predict_proba([text])[0]
            classes = self._pipeline.classes_
            best_idx = int(probs.argmax())
            intent = str(classes[best_idx])
            conf = round(float(probs[best_idx]), 4)
            return IntentPrediction(
                intent=intent,
                confidence=conf,
                band=self._band(conf),
                source="ml",
            )

        return IntentPrediction(intent="out_of_scope", confidence=0.2, band="LOW", source="rules")


_classifier: IntentClassifier | None = None


def get_intent_classifier() -> IntentClassifier:
    """Return the singleton IntentClassifier loaded at startup."""
    global _classifier
    if _classifier is None:
        _classifier = IntentClassifier()
    return _classifier
