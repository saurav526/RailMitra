"""One-off Gemini script to draft extra multilingual utterances for human review.

Outputs ONLY to data/nlu/generated_pending_review.csv — never auto-merged into
training_utterances.csv. Caches responses on disk for resumability and respects
configured rate limits.
"""

import asyncio
import hashlib
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.chatbot.llm.client import get_gemini_client  # noqa: E402

CACHE_DIR = REPO_ROOT / "data" / "nlu" / ".llm_draft_cache"
OUT_CSV = REPO_ROOT / "data" / "nlu" / "generated_pending_review.csv"


async def draft_utterances_for_intent(intent: str, language: str, count: int = 10) -> list[str]:
    """Draft `count` utterances for (intent, language) via Gemini with disk caching."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(f"{intent}:{language}:{count}".encode()).hexdigest()[:16]
    cache_file = CACHE_DIR / f"{key}.json"
    if cache_file.exists():
        return json.loads(cache_file.read_text(encoding="utf-8"))

    client = get_gemini_client()
    if not client.is_configured():
        return []

    prompt = (
        f"Generate {count} natural railway-enquiry user queries in '{language}' "
        f"for intent '{intent}'. Return ONLY a JSON array of strings."
    )
    raw = await client.generate(prompt)
    if not raw:
        return []

    try:
        items = json.loads(raw)
        if isinstance(items, list):
            cleaned = [str(x).strip() for x in items if str(x).strip()]
            cache_file.write_text(json.dumps(cleaned, ensure_ascii=False, indent=2), encoding="utf-8")
            return cleaned
    except Exception:
        pass
    return []


async def main() -> None:
    intents = ["live_status", "delay_info", "arrival_time", "trains_between", "platform_info"]
    langs = ["hi", "hi-Latn", "mr", "mr-Latn"]
    rows: list[str] = ["text,intent,language,source"]

    for intent in intents:
        for lang in langs:
            items = await draft_utterances_for_intent(intent, lang, count=10)
            for txt in items:
                safe = txt.replace('"', '""')
                rows.append(f'"{safe}",{intent},{lang},llm_drafted')
            await asyncio.sleep(0.5)

    OUT_CSV.write_text("\n".join(rows) + "\n", encoding="utf-8")
    print(f"Wrote {len(rows) - 1} drafted utterances for human review -> {OUT_CSV}")


if __name__ == "__main__":
    asyncio.run(main())
