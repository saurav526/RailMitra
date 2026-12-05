"""Train the multilingual RailMitra scikit-learn intent classifier and save artifacts."""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import LinearSVC

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.chatbot.language.transliteration import prepare_for_classifier  # noqa: E402

DATASET_PATH = REPO_ROOT / "data" / "nlu" / "training_utterances.csv"
MODEL_DIR = BACKEND_DIR / "app" / "chatbot" / "nlu" / "models"
MODEL_PATH = MODEL_DIR / "intent_classifier.joblib"
META_PATH = MODEL_DIR / "intent_metadata.json"
SPLIT_PATH = MODEL_DIR / "eval_split.json"


def build_pipeline() -> Pipeline:
    """Create a multilingual TF-IDF (word + char_wb n-grams) + calibrated LinearSVC pipeline."""
    features = FeatureUnion(
        [
            ("word_tfidf", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1)),
            (
                "char_tfidf",
                TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, min_df=2),
            ),
        ]
    )
    clf = CalibratedClassifierCV(
        estimator=LinearSVC(C=1.2, class_weight="balanced", random_state=42),
        cv=3,
        method="sigmoid",
    )
    return Pipeline([("features", features), ("clf", clf)])


def train_and_save(test_size: float = 0.2, random_state: int = 42) -> dict[str, object]:
    """Split dataset stratified by (intent, language), train classifier, and save artifacts."""
    df = pd.read_csv(DATASET_PATH)
    df["clf_text"] = df["text"].astype(str).apply(prepare_for_classifier)
    if "language" not in df.columns:
        df["language"] = "en"

    strat_key = df["intent"].astype(str) + "|" + df["language"].astype(str)
    x_train, x_test, y_train, y_test, l_train, l_test = train_test_split(
        df["clf_text"].tolist(),
        df["intent"].tolist(),
        df["language"].tolist(),
        test_size=test_size,
        stratify=strat_key,
        random_state=random_state,
    )

    pipeline = build_pipeline()
    pipeline.fit(x_train, y_train)

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, MODEL_PATH)

    with SPLIT_PATH.open("w", encoding="utf-8") as f:
        json.dump({"x_test": x_test, "y_test": y_test, "lang_test": l_test}, f, indent=2)

    train_acc = float(pipeline.score(x_train, y_train))
    metadata = {
        "version": "2.0.0-multilingual",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "total_samples": len(df),
        "train_samples": len(x_train),
        "eval_samples": len(x_test),
        "languages": sorted(df["language"].unique().tolist()),
        "intents": sorted(df["intent"].unique().tolist()),
        "train_accuracy": round(train_acc, 4),
    }
    with META_PATH.open("w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    return metadata


def main() -> None:
    meta = train_and_save()
    print(f"Trained multilingual intent classifier v{meta['version']} -> {MODEL_PATH}")
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
