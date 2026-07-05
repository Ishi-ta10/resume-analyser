"""Answer-quality classifier (LogisticRegression).

An independent, feature-based cross-check on the LLM's qualitative STAR
scoring of interview answers. It extracts structural features from an answer
(length, named-entity count via spaCy, count of quantifiable results, action
verbs, average sentence length) and predicts a strong/weak label.

As with the fit-score model there is no labelled answer corpus yet, so training
labels are bootstrapped from realistic synthetic feature distributions (strong
answers are longer, cite entities and numbers, use action verbs). The classifier
is what serves predictions; swap `bootstrap_dataset` for real labelled answers
later and retrain.
"""

from __future__ import annotations

import re
from functools import lru_cache

import joblib
import numpy as np
from pydantic import BaseModel
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from ml.artifacts import artifact_path

MODEL_FILE = "answer_quality_model.joblib"

FEATURE_ORDER = [
    "word_count",
    "entity_count",
    "number_count",
    "action_verb_count",
    "avg_sentence_len",
]

_NUMBER_RE = re.compile(r"\b\d+(?:\.\d+)?%?\b")
ACTION_VERBS = {
    "led", "build", "built", "design", "designed", "implement", "implemented",
    "improve", "improved", "reduce", "reduced", "increase", "increased",
    "launch", "launched", "develop", "developed", "create", "created",
    "manage", "managed", "optimize", "optimized", "deliver", "delivered",
    "drive", "drove", "achieve", "achieved", "automate", "automated",
    "scale", "scaled", "analyze", "analyzed", "resolve", "resolved", "own",
}


class AnswerFeatures(BaseModel):
    """Structural features extracted from an interview answer."""

    word_count: float = 0.0
    entity_count: float = 0.0
    number_count: float = 0.0
    action_verb_count: float = 0.0
    avg_sentence_len: float = 0.0

    def to_vector(self) -> list[float]:
        return [float(getattr(self, name)) for name in FEATURE_ORDER]


class AnswerQuality(BaseModel):
    """Prediction output: a strong/weak label with confidence + features."""

    label: str
    confidence: float
    features: AnswerFeatures


def extract_answer_features(answer: str) -> AnswerFeatures:
    """Extract structural features from an answer using spaCy."""
    from parsers.resume_parser import _get_nlp  # reuse the cached pipeline

    text = (answer or "").strip()
    if not text:
        return AnswerFeatures()

    doc = _get_nlp()(text)
    tokens = [t for t in doc if not t.is_space and not t.is_punct]
    word_count = len(tokens)
    entity_count = len(doc.ents)
    number_count = len(_NUMBER_RE.findall(text))
    action_verb_count = sum(1 for t in doc if t.lemma_.lower() in ACTION_VERBS)
    sentences = list(doc.sents)
    avg_sentence_len = (word_count / len(sentences)) if sentences else float(word_count)

    return AnswerFeatures(
        word_count=float(word_count),
        entity_count=float(entity_count),
        number_count=float(number_count),
        action_verb_count=float(action_verb_count),
        avg_sentence_len=float(avg_sentence_len),
    )


def bootstrap_dataset(n_samples: int = 240, seed: int = 7) -> tuple[np.ndarray, np.ndarray]:
    """Synthetic feature rows: label 1 = strong, 0 = weak."""
    rng = np.random.default_rng(seed)
    X: list[list[float]] = []
    y: list[int] = []
    for _ in range(n_samples):
        strong = rng.random() < 0.5
        if strong:
            row = [
                rng.normal(120, 30),  # word_count
                rng.normal(5, 2),     # entity_count
                rng.normal(4, 2),     # number_count
                rng.normal(4, 1.5),   # action_verb_count
                rng.normal(18, 4),    # avg_sentence_len
            ]
        else:
            row = [
                rng.normal(38, 15),
                rng.normal(1, 1),
                rng.normal(0.4, 0.7),
                rng.normal(1, 1),
                rng.normal(10, 3),
            ]
        X.append([max(0.0, v) for v in row])
        y.append(1 if strong else 0)
    return np.asarray(X), np.asarray(y)


def build_pipeline() -> Pipeline:
    return Pipeline(
        [
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(max_iter=1000)),
        ]
    )


def train() -> Pipeline:
    X, y = bootstrap_dataset()
    pipeline = build_pipeline()
    pipeline.fit(X, y)
    return pipeline


def train_and_save() -> Pipeline:
    pipeline = train()
    joblib.dump(pipeline, artifact_path(MODEL_FILE))
    return pipeline


@lru_cache
def _load_model() -> Pipeline:
    path = artifact_path(MODEL_FILE)
    if path.exists():
        return joblib.load(path)
    return train_and_save()


def predict_quality(answer: str) -> AnswerQuality:
    """Classify an interview answer as strong/weak with a confidence score."""
    features = extract_answer_features(answer)
    model = _load_model()
    vector = [features.to_vector()]
    label_idx = int(model.predict(vector)[0])
    proba = model.predict_proba(vector)[0]
    confidence = float(max(proba))
    return AnswerQuality(
        label="strong" if label_idx == 1 else "weak",
        confidence=round(confidence, 3),
        features=features,
    )


if __name__ == "__main__":
    # Standalone demo — trains, reports accuracy, scores two sample answers.
    #   python -m ml.answer_quality_model
    from sklearn.metrics import accuracy_score
    from sklearn.model_selection import train_test_split

    X, y = bootstrap_dataset()
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.25, random_state=0)
    pipe = build_pipeline().fit(X_tr, y_tr)
    print(f"holdout accuracy : {accuracy_score(y_te, pipe.predict(X_te)):.3f}")

    train_and_save()
    strong_answer = (
        "At Acme I led a team of four engineers to rebuild our recommendation "
        "pipeline. We migrated to Spark, reduced latency by 40% and increased "
        "click-through rate by 12% over three months, which drove $2M in revenue."
    )
    weak_answer = "I worked on some models and they were okay I think."
    for label, ans in [("strong", strong_answer), ("weak", weak_answer)]:
        result = predict_quality(ans)
        print(f"  [{label} sample] -> {result.label} ({result.confidence}) feats={result.features.to_vector()}")
