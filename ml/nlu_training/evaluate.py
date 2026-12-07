"""Evaluate the multilingual intent classifier per language and enforce macro-F1 gate."""

import json
import sys
from pathlib import Path

import joblib
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings  # noqa: E402

MODEL_DIR = BACKEND_DIR / "app" / "chatbot" / "nlu" / "models"
MODEL_PATH = MODEL_DIR / "intent_classifier.joblib"
SPLIT_PATH = MODEL_DIR / "eval_split.json"


def evaluate(min_macro_f1: float | None = None) -> dict[str, float]:
    """Load saved model and held-out split, print overall + per-language macro-F1."""
    threshold = min_macro_f1 if min_macro_f1 is not None else get_settings().NLU_MIN_MACRO_F1
    pipeline = joblib.load(MODEL_PATH)
    with SPLIT_PATH.open(encoding="utf-8") as f:
        split = json.load(f)

    x_test = split["x_test"]
    y_test = split["y_test"]
    lang_test = split.get("lang_test", ["en"] * len(y_test))

    y_pred = pipeline.predict(x_test)
    overall_acc = float(accuracy_score(y_test, y_pred))
    overall_f1 = float(f1_score(y_test, y_pred, average="macro"))
    labels = sorted(set(y_test))

    print(f"\nOverall Held-out Accuracy: {overall_acc:.4f} | Macro-F1: {overall_f1:.4f} ({len(y_test)} samples)\n")
    print(classification_report(y_test, y_pred, labels=labels, digits=3))

    per_lang_f1: dict[str, float] = {}
    print("Per-Language Metrics:")
    for lang in sorted(set(lang_test)):
        idxs = [i for i, sample_lang in enumerate(lang_test) if sample_lang == lang]
        yt = [y_test[i] for i in idxs]
        yp = [y_pred[i] for i in idxs]
        acc = float(accuracy_score(yt, yp))
        mf1 = float(f1_score(yt, yp, average="macro"))
        per_lang_f1[lang] = mf1
        print(f"  {lang:8s} -> accuracy={acc:.4f}, macro_f1={mf1:.4f} (n={len(idxs)})")

    print("\nConfusion Matrix (rows=true, cols=pred):")
    print(confusion_matrix(y_test, y_pred, labels=labels))

    below = {k: v for k, v in per_lang_f1.items() if v < threshold}
    if below:
        print(f"\nERROR: Languages below macro-F1 threshold ({threshold:.2f}): {below}", file=sys.stderr)
        sys.exit(1)

    return per_lang_f1


def main() -> None:
    evaluate()


if __name__ == "__main__":
    main()
