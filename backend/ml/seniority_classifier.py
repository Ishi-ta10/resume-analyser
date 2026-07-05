"""Seniority classifier (LogisticRegression on TF-IDF).

Learns to predict mid vs senior (or whatever labels exist) from job-description
text. It trains primarily on `jd_corpus.raw_text` with the existing `seniority`
labels, and — because that table is small — optionally augments the training
set with `jd_chunks.chunk_text` that inherit their parent posting's label. The
fitted pipeline is cached to disk so it is not retrained on every request.
"""

from __future__ import annotations

from functools import lru_cache

import joblib
from sklearn.linear_model import LogisticRegression
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import Pipeline

from db.supabase_client import get_supabase
from ml.artifacts import artifact_path

MODEL_FILE = "seniority_classifier.joblib"


def fetch_training_data(augment_with_chunks: bool = True) -> tuple[list[str], list[str]]:
    """Assemble (texts, seniority_labels) from Supabase."""
    client = get_supabase()
    corpus = client.table("jd_corpus").select("id, raw_text, seniority").execute().data or []

    texts: list[str] = []
    labels: list[str] = []
    id_to_seniority: dict[str, str] = {}
    for row in corpus:
        if row.get("raw_text") and row.get("seniority"):
            texts.append(row["raw_text"])
            labels.append(row["seniority"])
            id_to_seniority[row["id"]] = row["seniority"]

    if augment_with_chunks:
        chunks = client.table("jd_chunks").select("jd_id, chunk_text").execute().data or []
        for chunk in chunks:
            seniority = id_to_seniority.get(chunk.get("jd_id"))
            if seniority and (chunk.get("chunk_text") or "").strip():
                texts.append(chunk["chunk_text"])
                labels.append(seniority)

    return texts, labels


def build_pipeline() -> Pipeline:
    return Pipeline(
        [
            (
                "tfidf",
                TfidfVectorizer(
                    stop_words="english",
                    ngram_range=(1, 2),
                    min_df=1,
                    sublinear_tf=True,
                ),
            ),
            ("clf", LogisticRegression(max_iter=1000, class_weight="balanced")),
        ]
    )


def train(texts: list[str], labels: list[str]) -> Pipeline:
    if len(set(labels)) < 2:
        raise ValueError("Need at least 2 distinct seniority classes to train.")
    pipeline = build_pipeline()
    pipeline.fit(texts, labels)
    return pipeline


def train_and_save() -> Pipeline:
    texts, labels = fetch_training_data()
    pipeline = train(texts, labels)
    joblib.dump(pipeline, artifact_path(MODEL_FILE))
    return pipeline


@lru_cache
def _load_model() -> Pipeline:
    path = artifact_path(MODEL_FILE)
    if path.exists():
        return joblib.load(path)
    return train_and_save()


def predict_seniority(text: str) -> str:
    """Predict the seniority label for a piece of text."""
    if not text or not text.strip():
        return "unknown"
    return str(_load_model().predict([text])[0])


def predict_seniority_proba(text: str) -> dict[str, float]:
    """Return per-class probabilities for the given text."""
    if not text or not text.strip():
        return {}
    model = _load_model()
    proba = model.predict_proba([text])[0]
    return {str(cls): float(p) for cls, p in zip(model.classes_, proba)}


def _synthetic_training_data() -> tuple[list[str], list[str]]:
    """Fallback dataset so the demo/model works with no DB connection."""
    senior = [
        "Lead the design of large-scale machine learning systems and mentor engineers.",
        "Own architecture decisions, drive technical strategy across multiple teams.",
        "Principal data scientist defining the ML roadmap and coaching senior staff.",
        "Set best practices for MLOps and lead cross-functional model deployments.",
        "Architect distributed data platforms and guide junior engineers.",
        "Define experimentation strategy and lead a team of data scientists.",
    ]
    mid = [
        "Build and evaluate machine learning models under senior guidance.",
        "Develop data pipelines and contribute to feature engineering tasks.",
        "Implement REST APIs and support model deployment with the team.",
        "Analyse datasets, run experiments and report findings to stakeholders.",
        "Train classifiers and maintain existing production models.",
        "Write SQL queries and build dashboards to support product analytics.",
    ]
    texts = senior + mid
    labels = ["senior"] * len(senior) + ["mid"] * len(mid)
    return texts, labels


if __name__ == "__main__":
    # Standalone demo — DB first, synthetic fallback.  python -m ml.seniority_classifier
    try:
        texts, labels = fetch_training_data()
        if len(set(labels)) < 2:
            raise ValueError("insufficient classes in DB")
        source = f"Supabase ({len(texts)} samples)"
    except Exception as exc:
        print("DB unavailable, using synthetic data:", exc)
        texts, labels = _synthetic_training_data()
        source = "synthetic"

    model = train(texts, labels)
    print(f"source  : {source}")
    print(f"classes : {list(model.classes_)}")
    for probe in [
        "Lead a team of engineers and own the ML platform architecture.",
        "Assist with building models and writing SQL under supervision.",
    ]:
        pred = model.predict([probe])[0]
        proba = {str(c): round(float(p), 3) for c, p in zip(model.classes_, model.predict_proba([probe])[0])}
        print(f"  '{probe[:45]}...' -> {pred}  {proba}")
