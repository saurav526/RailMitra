"""Fuzzy matching helpers for train names and station names/aliases."""

from dataclasses import dataclass
from difflib import SequenceMatcher

try:
    from rapidfuzz import fuzz as _rf_fuzz
except ImportError:  # pragma: no cover - host fallback
    _rf_fuzz = None


@dataclass
class FuzzyCandidate:
    """Candidate match returned by fuzzy matcher."""

    key: str  # canonical train_number or station_code
    label: str  # display name
    score: float
    matched_on: str


def token_set_score(query: str, candidate: str) -> float:
    """Compute token-set similarity (0..100)."""
    q = " ".join(query.lower().split())
    c = " ".join(candidate.lower().split())
    if not q or not c:
        return 0.0
    if q == c:
        return 100.0
    if _rf_fuzz is not None:
        return float(_rf_fuzz.token_set_ratio(q, c))

    q_tokens = set(q.split())
    c_tokens = set(c.split())
    inter = " ".join(sorted(q_tokens & c_tokens))
    if not inter:
        return round(SequenceMatcher(None, q, c).ratio() * 100.0, 2)
    s1 = SequenceMatcher(None, inter, " ".join(sorted(q_tokens))).ratio()
    s2 = SequenceMatcher(None, inter, " ".join(sorted(c_tokens))).ratio()
    s3 = SequenceMatcher(None, " ".join(sorted(q_tokens)), " ".join(sorted(c_tokens))).ratio()
    return round(max(s1, s2, s3) * 100.0, 2)


def partial_score(query: str, candidate: str) -> float:
    """Compute partial/substring similarity (0..100)."""
    q = " ".join(query.lower().split())
    c = " ".join(candidate.lower().split())
    if not q or not c:
        return 0.0
    shorter = min(len(q), len(c))
    longer = max(len(q), len(c))
    if q in c or c in q:
        if shorter >= 4 and shorter / longer >= 0.4:
            return 92.0
    if _rf_fuzz is not None and shorter >= 4 and shorter / longer >= 0.35:
        return float(_rf_fuzz.partial_ratio(q, c))
    return round(SequenceMatcher(None, q, c).ratio() * 100.0, 2)


def combined_score(query: str, candidate: str) -> float:
    """Blend token_set_ratio and partial_ratio for typo-tolerant matching."""
    q = " ".join(query.lower().split())
    c = " ".join(candidate.lower().split())
    if q == c:
        return 100.0
    ts = token_set_score(q, c)
    ps = partial_score(q, c)
    seq = round(SequenceMatcher(None, q, c).ratio() * 100.0, 2)
    return round(max(ts * 0.65 + seq * 0.35, ps * 0.75 + seq * 0.25), 2)


def rank_candidates(
    query: str,
    items: list[tuple[str, str, str]],  # (canonical_key, display_label, searchable_text)
    min_score: float = 55.0,
    top_k: int = 3,
) -> list[FuzzyCandidate]:
    """Rank unique canonical keys by best fuzzy score against searchable_text."""
    best: dict[str, FuzzyCandidate] = {}
    for key, label, text in items:
        score = combined_score(query, text)
        if score < min_score:
            continue
        prev = best.get(key)
        if prev is None or score > prev.score:
            best[key] = FuzzyCandidate(key=key, label=label, score=score, matched_on=text)

    ranked = sorted(best.values(), key=lambda c: (-c.score, c.key))
    return ranked[:top_k]
