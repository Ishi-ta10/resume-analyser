"""Fit-score regression model.

Turns engineered resume-vs-role features into a calibrated 0-100 fit score.

There is no labelled outcome data yet (nobody has told us "this resume scored
72 for this role"), so we bootstrap training labels from a **documented,
transparent heuristic** (a weighted sum of the features) plus a little noise,
then fit a GradientBoostingRegressor to that. The regressor — not the heuristic
— is what serves predictions, and the code is structured so that when real
labels become available you only need to swap out `bootstrap_dataset` for a
loader of real (features, score) pairs and retrain.
"""

from __future__ import annotations

from functools import lru_cache

import joblib
import numpy as np
from pydantic import BaseModel
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.linear_model import Ridge

from ml.artifacts import artifact_path

MODEL_FILE = "fit_score_model.joblib"

FEATURE_ORDER = [
    "skill_overlap",       # fraction of JD-required skills present in the resume
    "avg_similarity",      # mean semantic similarity of retrieved JD chunks
    "seniority_match",     # 1.0 exact, 0.5 unknown, 0.0 mismatch
    "keyword_density",     # fraction of resume skills that appear in the JD text
    "resume_skill_ratio",  # breadth of the resume's skill set (saturating)
]

# Documented heuristic weights — used ONLY to bootstrap labels. Sum ~= 1.0.
HEURISTIC_WEIGHTS = {
    "skill_overlap": 0.40,
    "avg_similarity": 0.25,
    "seniority_match": 0.20,
    "keyword_density": 0.10,
    "resume_skill_ratio": 0.05,
}


class FitFeatures(BaseModel):
    """Engineered features fed to the fit-score model."""

    skill_overlap: float = 0.0
    avg_similarity: float = 0.0
    seniority_match: float = 0.5
    keyword_density: float = 0.0
    resume_skill_ratio: float = 0.0

    def to_vector(self) -> list[float]:
        return [float(getattr(self, name)) for name in FEATURE_ORDER]


def compute_features(
    resume_skills: list[str],
    jd_chunks: list,
    resume_seniority: str | None = None,
    target_seniority: str | None = None,
) -> FitFeatures:
    """Build a `FitFeatures` from a resume and retrieved JD chunks.

    ``jd_chunks`` items are expected to expose ``.chunk_text`` and
    ``.similarity`` (i.e. `rag.retriever.RetrievedChunk`).
    """
    # Imported lazily to avoid loading spaCy unless a real analysis runs.
    from parsers.resume_parser import extract_skills

    resume_set = {s.lower() for s in resume_skills if s}
    jd_text = "\n".join(getattr(c, "chunk_text", "") or "" for c in jd_chunks)
    jd_text_low = jd_text.lower()
    jd_skills = {s.lower() for s in extract_skills(jd_text)} if jd_text.strip() else set()

    if jd_skills:
        skill_overlap = len(resume_set & jd_skills) / len(jd_skills)
    else:
        skill_overlap = 0.0

    sims = [float(getattr(c, "similarity", 0.0) or 0.0) for c in jd_chunks]
    avg_similarity = float(np.clip(np.mean(sims), 0.0, 1.0)) if sims else 0.0

    if resume_seniority and target_seniority:
        seniority_match = 1.0 if resume_seniority.lower() == target_seniority.lower() else 0.0
    else:
        seniority_match = 0.5

    if resume_set:
        present = sum(1 for s in resume_set if s in jd_text_low)
        keyword_density = present / len(resume_set)
        resume_skill_ratio = min(len(resume_set) / 15.0, 1.0)
    else:
        keyword_density = 0.0
        resume_skill_ratio = 0.0

    return FitFeatures(
        skill_overlap=skill_overlap,
        avg_similarity=avg_similarity,
        seniority_match=seniority_match,
        keyword_density=keyword_density,
        resume_skill_ratio=resume_skill_ratio,
    )


def _heuristic_score(feature_row: dict[str, float]) -> float:
    """The transparent bootstrap label: weighted sum -> 0-100."""
    return 100.0 * sum(HEURISTIC_WEIGHTS[k] * feature_row[k] for k in FEATURE_ORDER)


def bootstrap_dataset(n_samples: int = 150, seed: int = 42) -> tuple[np.ndarray, np.ndarray]:
    """Generate synthetic (features, score) pairs from the heuristic + noise."""
    rng = np.random.default_rng(seed)
    features_matrix: list[list[float]] = []
    scores: list[float] = []
    for _ in range(n_samples):
        row = {
            "skill_overlap": float(rng.beta(2, 2)),
            "avg_similarity": float(rng.uniform(0.15, 0.9)),
            "seniority_match": float(rng.choice([0.0, 0.5, 1.0])),
            "keyword_density": float(rng.beta(2, 2)),
            "resume_skill_ratio": float(rng.uniform(0.0, 1.0)),
        }
        score = _heuristic_score(row) + rng.normal(0.0, 4.0)
        features_matrix.append([row[k] for k in FEATURE_ORDER])
        scores.append(float(np.clip(score, 0.0, 100.0)))
    return np.asarray(features_matrix), np.asarray(scores)


def train(model_type: str = "gbr") -> object:
    X, y = bootstrap_dataset()
    if model_type == "ridge":
        model = Ridge(alpha=1.0)
    else:
        model = GradientBoostingRegressor(random_state=42, n_estimators=200, max_depth=3)
    model.fit(X, y)
    return model


def train_and_save(model_type: str = "gbr") -> object:
    model = train(model_type)
    joblib.dump(model, artifact_path(MODEL_FILE))
    return model


@lru_cache
def _load_model() -> object:
    path = artifact_path(MODEL_FILE)
    if path.exists():
        return joblib.load(path)
    return train_and_save()


def predict_fit_score(features: FitFeatures) -> float:
    """Predict a calibrated 0-100 fit score from engineered features."""
    prediction = float(_load_model().predict([features.to_vector()])[0])
    return round(float(np.clip(prediction, 0.0, 100.0)), 1)


if __name__ == "__main__":
    # Standalone demo — trains on bootstrapped data and evaluates.
    #   python -m ml.fit_score_model
    from sklearn.metrics import r2_score
    from sklearn.model_selection import train_test_split

    X, y = bootstrap_dataset()
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.25, random_state=0)
    model = GradientBoostingRegressor(random_state=42, n_estimators=200, max_depth=3)
    model.fit(X_train, y_train)
    print(f"holdout R^2 : {r2_score(y_test, model.predict(X_test)):.3f}")

    strong = FitFeatures(skill_overlap=0.85, avg_similarity=0.72, seniority_match=1.0, keyword_density=0.8, resume_skill_ratio=0.9)
    weak = FitFeatures(skill_overlap=0.15, avg_similarity=0.30, seniority_match=0.0, keyword_density=0.2, resume_skill_ratio=0.3)
    train_and_save()
    print(f"strong candidate fit score : {predict_fit_score(strong)}")
    print(f"weak candidate fit score   : {predict_fit_score(weak)}")
