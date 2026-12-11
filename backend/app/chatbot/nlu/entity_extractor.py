"""Rule-based + fuzzy entity extractor for Indian Railways queries."""

import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.chatbot.language.transliteration import devanagari_to_ascii_digits, normalize_devanagari
from app.chatbot.nlu.fuzzy_matcher import FuzzyCandidate, rank_candidates
from app.models.station import Station, StationAlias
from app.models.train import Train, TrainAlias
from app.utils.time_utils import IST, now_ist

_TRAIN_NUM_RE = re.compile(r"\b(\d{5})\b")
_DATE_DM_RE = re.compile(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b")
_DATE_MONTH_RE = re.compile(
    r"\b(\d{1,2})\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\b",
    re.I,
)
_WEEKDAY_RE = re.compile(
    r"\b(?:(next|this|on|every)\s+)?(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
    re.I,
)

_MONTH_MAP = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "sept": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}
_WEEKDAY_MAP = {
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
    "sunday": 6,
}

_FROM_CUES = ("from", "departing", "leaving")
_TO_CUES = ("to", "till", "until", "reach", "reaching", "for", "towards")
_AT_CUES = ("at", "in", "on", "par", "mein")
_STATION_CONTEXT_CUES = _FROM_CUES + _TO_CUES + _AT_CUES + ("station", "jn", "junction", "between", "and")

_KAL_PAST_CUES = ("gayi", "gaya", "aayi", "aaya", "thi", "tha", "chali", "was", "reached", "departed", "गई", "गया", "आयी", "आई", "थी", "था", "चली")
_KAL_FUTURE_CUES = ("jayegi", "jaegi", "aayegi", "ayegi", "chalegi", "will", "morning", "evening", "subah", "shaam", "जाएगी", "आएगी", "चलेगी", "सुबह", "शाम", "रात्री", "रात")

_GENERIC_TRAIN_WORDS = {"rajdhani", "shatabdi", "duronto", "vande bharat", "tejas", "express", "superfast"}
_STOP_WORDS_FOR_TRAIN = {
    "where",
    "is",
    "the",
    "train",
    "now",
    "how",
    "late",
    "when",
    "will",
    "reach",
    "depart",
    "from",
    "to",
    "at",
    "which",
    "platform",
    "status",
    "today",
    "tomorrow",
    "yesterday",
    "kal",
    "trains",
    "between",
    "schedule",
    "route",
    "cancelled",
    "hi",
    "hello",
    "thanks",
    "help",
    "and",
    "it",
    "its",
    "this",
    "that",
    "what",
    "about",
    "of",
    "for",
    "in",
    "on",
    "a",
    "an",
    "my",
    "me",
    "show",
    "tell",
    "give",
    "please",
    "wahi",
    "same",
    "live",
    "running",
    "current",
    "location",
    "track",
    "arrival",
    "departure",
    "delay",
    "delayed",
    "cancel",
    "cancellation",
    "pnr",
    "seat",
    "seats",
    "availability",
    "available",
    "timetable",
    "halts",
    "stops",
    "info",
    "details",
    "number",
    "check",
    "find",
    "eta",
    "next",
    "last",
    "station",
}


@dataclass
class EntityCatalog:
    """In-memory lookup catalog of trains, stations, and aliases."""

    trains_by_number: dict[str, str] = field(default_factory=dict)  # number -> name
    trains_by_number_hi: dict[str, str] = field(default_factory=dict)  # number -> name_hi
    train_aliases: dict[str, str] = field(default_factory=dict)  # lowercase alias -> number
    stations_by_code: dict[str, str] = field(default_factory=dict)  # CODE -> name
    stations_by_code_hi: dict[str, str] = field(default_factory=dict)  # CODE -> name_hi
    stations_by_code_mr: dict[str, str] = field(default_factory=dict)  # CODE -> name_mr
    station_aliases: dict[str, str] = field(default_factory=dict)  # lowercase alias -> CODE

    @classmethod
    async def load_from_db(cls, db: AsyncSession) -> "EntityCatalog":
        """Load trains, stations, and aliases from Postgres."""
        trains = (await db.scalars(select(Train))).all()
        t_aliases = (await db.scalars(select(TrainAlias))).all()
        stations = (await db.scalars(select(Station))).all()
        s_aliases = (await db.scalars(select(StationAlias))).all()

        return cls(
            trains_by_number={t.number: t.name for t in trains},
            trains_by_number_hi={t.number: (t.name_hi or t.name) for t in trains},
            train_aliases={ta.alias.lower(): ta.train_number for ta in t_aliases},
            stations_by_code={s.code: s.name for s in stations},
            stations_by_code_hi={s.code: (s.name_hi or s.name) for s in stations},
            stations_by_code_mr={s.code: (s.name_mr or s.name_hi or s.name) for s in stations},
            station_aliases={sa.alias.lower(): sa.station_code for sa in s_aliases},
        )


@dataclass
class ExtractedEntities:
    """Structured output of NLU entity extraction."""

    train_number: str | None = None
    train_name: str | None = None
    from_station: str | None = None
    to_station: str | None = None
    at_station: str | None = None
    travel_date: date | None = None
    date_text: str | None = None
    date_ambiguous: bool = False
    pnr: str | None = None
    confidences: dict[str, float] = field(default_factory=dict)
    spans: dict[str, str] = field(default_factory=dict)
    train_candidates: list[FuzzyCandidate] = field(default_factory=list)
    station_candidates: list[FuzzyCandidate] = field(default_factory=list)


def extract_date(text: str, ref_now: datetime | None = None) -> tuple[date | None, str | None, bool]:
    """Extract IST date from natural language, handling 'kal'/'कल' tense ambiguity."""
    now = ref_now.astimezone(IST) if ref_now is not None else now_ist()
    today = now.date()
    norm = devanagari_to_ascii_digits(text)
    lower = norm.lower()

    if re.search(r"\b(day\s+after\s+tomorrow|parso)\b", lower) or "परसों" in norm or "परवा" in norm:
        return today + timedelta(days=2), "day after tomorrow", False
    if re.search(r"\b(tomorrow|tmrw|tmw)\b", lower) or "उद्या" in norm:
        return today + timedelta(days=1), "tomorrow", False
    if re.search(r"\b(yesterday|yday)\b", lower) or re.search(r"(?<![\u0900-\u097F])काल(?![\u0900-\u097F])", norm):
        return today - timedelta(days=1), "yesterday", False
    if re.search(r"\b(today|aaj)\b", lower) or "आज" in norm:
        return today, "today", False

    if re.search(r"\bkal\b", lower) or re.search(r"(?<![\u0900-\u097F])कल(?![\u0900-\u097F])", norm):
        has_past = any(
            (re.search(rf"\b{re.escape(c)}\b", lower) if c.isascii() else c in norm)
            for c in _KAL_PAST_CUES
        )
        has_future = any(
            (re.search(rf"\b{re.escape(c)}\b", lower) if c.isascii() else c in norm)
            for c in _KAL_FUTURE_CUES
        )
        if has_past and not has_future:
            return today - timedelta(days=1), "kal (yesterday)", False
        if has_future and not has_past:
            return today + timedelta(days=1), "kal (tomorrow)", False
        return None, "कल" if "कल" in norm else "kal", True

    m_wd = _WEEKDAY_RE.search(lower)
    if m_wd:
        prefix_kw = (m_wd.group(1) or "").lower()
        target_wd = _WEEKDAY_MAP[m_wd.group(2).lower()]
        days_ahead = (target_wd - today.weekday()) % 7
        if prefix_kw == "next" and days_ahead == 0:
            days_ahead = 7
        return today + timedelta(days=days_ahead), m_wd.group(0), False

    m_mon = _DATE_MONTH_RE.search(lower)
    if m_mon:
        day = int(m_mon.group(1))
        month = _MONTH_MAP[m_mon.group(2).lower()[:4] if m_mon.group(2).lower().startswith("sept") else m_mon.group(2).lower()[:3]]
        year = today.year
        try:
            parsed = date(year, month, day)
            if parsed < today - timedelta(days=30):
                parsed = date(year + 1, month, day)
            return parsed, m_mon.group(0), False
        except ValueError:
            pass

    m_dm = _DATE_DM_RE.search(lower)
    if m_dm:
        day = int(m_dm.group(1))
        month = int(m_dm.group(2))
        year = int(m_dm.group(3)) if m_dm.group(3) else today.year
        if year < 100:
            year += 2000
        try:
            return date(year, month, day), m_dm.group(0), False
        except ValueError:
            pass

    return None, None, False


def _extract_stations(
    original_text: str,
    normalized_text: str,
    catalog: EntityCatalog,
) -> tuple[list[tuple[int, str, str, float]], list[FuzzyCandidate]]:
    """Find station matches as (start_pos, code, matched_span, confidence) using word boundaries."""
    found: list[tuple[int, str, str, float]] = []
    seen_codes: set[str] = set()
    lower_norm = normalized_text.lower()

    # 1. Exact station codes (and 2-letter uppercase aliases like ND) with word boundaries
    code_candidates: list[tuple[str, str]] = [(code, code) for code in catalog.stations_by_code.keys()]
    for alias, code in catalog.station_aliases.items():
        if len(alias) == 2 and alias.isascii():
            code_candidates.append((alias.upper(), code))

    matched_intervals: list[tuple[int, int]] = []

    def _overlaps(start: int, end: int) -> bool:
        return any(not (end <= s or start >= e) for s, e in matched_intervals)

    for token, canonical_code in sorted(code_candidates, key=lambda x: len(x[0]), reverse=True):
        pattern = re.compile(rf"\b{re.escape(token)}\b", re.I)
        for m in pattern.finditer(normalized_text):
            matched_raw = m.group(0)
            if len(token) <= 2:
                is_upper_in_orig = token in original_text.split()
                prefix = lower_norm[max(0, m.start() - 25) : m.start()]
                suffix = lower_norm[m.end() : m.end() + 20]
                has_cue = any(re.search(rf"\b{cue}\b", prefix) for cue in _STATION_CONTEXT_CUES) or any(
                    c in suffix for c in (" से", " पासून", " तक", " पर्यंत", " se ", " tak ")
                )
                if not (is_upper_in_orig or has_cue):
                    continue
            if canonical_code not in seen_codes and not _overlaps(m.start(), m.end()):
                found.append((m.start(), canonical_code, matched_raw, 1.0))
                seen_codes.add(canonical_code)
                matched_intervals.append((m.start(), m.end()))

    # 2. Exact station names & aliases with word boundaries (longest first)
    name_entries: list[tuple[str, str, float]] = []
    for alias, code in catalog.station_aliases.items():
        if len(alias) >= 3:
            name_entries.append((alias, code, 0.96))
    for code, name in catalog.stations_by_code.items():
        name_entries.append((name.lower(), code, 0.98))
    name_entries.sort(key=lambda x: len(x[0]), reverse=True)

    for phrase, code, conf in name_entries:
        if code in seen_codes:
            continue
        if phrase.isascii():
            m = re.search(rf"\b{re.escape(phrase)}\b", lower_norm)
        else:
            m = re.search(rf"(?<![\u0900-\u097F]){re.escape(phrase)}(?![\u0900-\u097F])", lower_norm)
        if m and not _overlaps(m.start(), m.end()):
            found.append((m.start(), code, m.group(0), conf))
            seen_codes.add(code)
            matched_intervals.append((m.start(), m.end()))

    found.sort(key=lambda x: x[0])
    return found, []


def _assign_station_roles(
    normalized_text: str,
    station_hits: list[tuple[int, str, str, float]],
) -> tuple[str | None, str | None, str | None]:
    """Assign from_station, to_station, at_station using cue words."""
    if not station_hits:
        return None, None, None

    lower = normalized_text.lower()
    from_stn: str | None = None
    to_stn: str | None = None
    at_stn: str | None = None

    # Special case: "between X and Y" / "X aur Y" / "X ani Y" / "X te Y"
    if len(station_hits) >= 2 and any(
        w in lower for w in ("between", " aur ", " ani ", " te ", " ते ")
    ):
        return station_hits[0][1], station_hits[1][1], None

    # Pass 1: assign stations with explicit directional/location cues first
    unassigned: list[str] = []
    for pos, code, span, _ in station_hits:
        prefix = lower[max(0, pos - 24) : pos]
        suffix = lower[pos + len(span) : pos + len(span) + 20]
        if any(re.search(rf"\b{c}\s*$", prefix) for c in _FROM_CUES) or any(
            s in suffix for s in (" से", " पासून", " pasun", " se ")
        ):
            from_stn = code
        elif any(re.search(rf"\b{c}\s*$", prefix) for c in _TO_CUES) or any(
            s in suffix for s in (" तक", " पर्यंत", " paryant", " tak ")
        ):
            to_stn = code
        elif any(re.search(rf"\b{c}\s*$", prefix) for c in _AT_CUES) or any(
            s in suffix for s in (" पर", " में", " मध्ये", " ला")
        ):
            at_stn = code
        else:
            unassigned.append(code)

    # Pass 2: assign remaining stations to open slots without overwriting explicit cues
    for code in unassigned:
        if len(station_hits) == 1:
            at_stn = code
        elif from_stn is None:
            from_stn = code
        elif to_stn is None:
            to_stn = code

    return from_stn, to_stn, at_stn


def extract_entities(
    original_text: str,
    normalized_text: str,
    catalog: EntityCatalog,
    ref_now: datetime | None = None,
) -> ExtractedEntities:
    """Extract train_number, train_name, stations (from/to/at), and date."""
    out = ExtractedEntities()
    norm_deva = normalize_devanagari(original_text)
    search_text = normalize_devanagari(normalized_text)

    # 1. Train number (5 digits, including Devanagari digits converted to ASCII)
    for m in _TRAIN_NUM_RE.finditer(search_text):
        num = m.group(1)
        if num in catalog.trains_by_number:
            out.train_number = num
            out.train_name = catalog.trains_by_number[num]
            out.confidences["train_number"] = 1.0
            out.spans["train_number"] = num
            break

    # 2. Stations (use original Devanagari-normalized text so postpositions stay intact)
    station_hits, _ = _extract_stations(original_text, norm_deva, catalog)
    if station_hits:
        from_stn, to_stn, at_stn = _assign_station_roles(norm_deva, station_hits)
        out.from_station = from_stn
        out.to_station = to_stn
        out.at_station = at_stn
        for _, code, span, conf in station_hits:
            out.spans[f"station:{code}"] = span
            out.confidences[f"station:{code}"] = conf

    # 3. Direct Devanagari / non-ASCII train alias match before fuzzy Latin matching
    if out.train_number is None:
        lower_orig = norm_deva.lower()
        for alias, num in sorted(catalog.train_aliases.items(), key=lambda x: len(x[0]), reverse=True):
            if not alias.isascii() and alias in lower_orig and num in catalog.trains_by_number:
                out.train_number = num
                out.train_name = catalog.trains_by_number[num]
                out.confidences["train_name"] = 0.96
                out.spans["train_name"] = alias
                break

    # 4. Train name / alias fuzzy matching (when no exact 5-digit train_number)
    if out.train_number is None:
        lower = normalized_text.lower()
        # Strip known station spans and stop-words to isolate candidate train phrase
        cleaned_tokens = [
            tok
            for tok in re.findall(r"[a-z0-9]+", lower)
            if tok not in _STOP_WORDS_FOR_TRAIN
        ]
        # Also remove matched station words
        station_words = {
            w
            for _, _, span, _ in station_hits
            for w in span.lower().split()
        }
        candidate_phrase = " ".join(t for t in cleaned_tokens if t not in station_words).strip()

        if len(candidate_phrase) >= 4:
            # Check if user typed a generic train type word like "shatabdi" or "vande bharat"
            if candidate_phrase in _GENERIC_TRAIN_WORDS:
                matching = [
                    FuzzyCandidate(key=num, label=name, score=80.0, matched_on=name)
                    for num, name in catalog.trains_by_number.items()
                    if candidate_phrase in name.lower()
                ]
                if len(matching) > 1:
                    out.train_candidates = matching[:3]
                elif len(matching) == 1:
                    out.train_number = matching[0].key
                    out.train_name = matching[0].label
                    out.confidences["train_name"] = 0.85
            else:
                items: list[tuple[str, str, str]] = [
                    (num, name, name) for num, name in catalog.trains_by_number.items()
                ]
                for alias, num in catalog.train_aliases.items():
                    if num in catalog.trains_by_number:
                        items.append((num, catalog.trains_by_number[num], alias))

                ranked = rank_candidates(candidate_phrase, items, min_score=62.0, top_k=3)
                if ranked:
                    top = ranked[0]
                    second_score = ranked[1].score if len(ranked) > 1 else 0.0
                    # Confident if >= 84 and clearly ahead of #2 (or same train)
                    if top.score >= 84.0 and (top.score - second_score >= 6.0 or len(ranked) == 1):
                        out.train_number = top.key
                        out.train_name = top.label
                        out.confidences["train_name"] = round(top.score / 100.0, 2)
                        out.spans["train_name"] = candidate_phrase
                    else:
                        out.train_candidates = ranked

    # 5. Date
    t_date, d_text, d_ambig = extract_date(f"{norm_deva} {search_text}", ref_now=ref_now)
    out.travel_date = t_date
    out.date_text = d_text
    out.date_ambiguous = d_ambig
    if t_date is not None:
        out.confidences["date"] = 0.95
        out.spans["date"] = d_text or t_date.isoformat()

    return out
