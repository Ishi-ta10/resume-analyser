"""Resume anomaly detector (IsolationForest).

Flags resumes whose timeline/experience profile is statistically unusual —
potential red flags such as claiming more years of experience than are possible
since graduation, or a career span that is inconsistent with the stated
experience. The IsolationForest is trained on a synthetic distribution of
*plausible* resume profiles; anything far from that distribution is flagged.
Rule-based reasons are attached alongside the model's verdict so the output is
explainable rather than a bare anomaly score.
"""

from __future__ import annotations

from datetime import datetime
from functools import lru_cache

import joblib
import numpy as np
from pydantic import BaseModel
from sklearn.ensemble import IsolationForest

from ml.artifacts import artifact_path

MODEL_FILE = "anomaly_detector.joblib"

FEATURE_ORDER = [
    "years_experience",
    "years_since_grad",
    "exp_minus_since_grad",
    "career_span",
    "num_distinct_years",
]


class AnomalyFeatures(BaseModel):
    years_experience: float = 0.0
    years_since_grad: float = 0.0
    exp_minus_since_grad: float = 0.0
    career_span: float = 0.0
    num_distinct_years: float = 0.0

    def to_vector(self) -> list[float]:
        return [float(getattr(self, name)) for name in FEATURE_ORDER]


class AnomalyReport(BaseModel):
    is_anomaly: bool
    score: float
    reasons: list[str]
    features: AnomalyFeatures


def compute_features(parsed) -> AnomalyFeatures:
    """Build anomaly features from a `parsers.resume_parser.ParsedResume`."""
    now = datetime.now().year
    years_experience = float(getattr(parsed, "years_experience", 0) or 0)
    grad_year = getattr(parsed, "graduation_year", None)
    detected_years = list(getattr(parsed, "detected_years", []) or [])

    years_since_grad = float(now - grad_year) if grad_year else years_experience
    exp_minus_since_grad = years_experience - years_since_grad
    career_span = float(max(detected_years) - min(detected_years)) if len(detected_years) >= 2 else years_experience
    num_distinct_years = float(len(set(detected_years)))

    return AnomalyFeatures(
        years_experience=years_experience,
        years_since_grad=years_since_grad,
        exp_minus_since_grad=exp_minus_since_grad,
        career_span=career_span,
        num_distinct_years=num_distinct_years,
    )


def bootstrap_normal(n_samples: int = 400, seed: int = 13) -> np.ndarray:
    """Synthetic distribution of *plausible* resume timelines."""
    rng = np.random.default_rng(seed)
    rows: list[list[float]] = []
    for _ in range(n_samples):
        years_since_grad = int(rng.integers(0, 25))
        # Experience is normally slightly less than time since graduation.
        experience = max(0, years_since_grad - int(rng.integers(0, 3)))
        exp_minus = experience - years_since_grad
        career_span = max(experience, int(rng.integers(0, years_since_grad + 1)))
        distinct = int(rng.integers(2, 8))
        rows.append([experience, years_since_grad, exp_minus, career_span, distinct])
    return np.asarray(rows, dtype=float)


def train_and_save() -> IsolationForest:
    model = IsolationForest(random_state=42, contamination=0.08, n_estimators=200)
    model.fit(bootstrap_normal())
    joblib.dump(model, artifact_path(MODEL_FILE))
    return model


@lru_cache
def _load_model() -> IsolationForest:
    path = artifact_path(MODEL_FILE)
    if path.exists():
        return joblib.load(path)
    return train_and_save()


def _rule_reasons(features: AnomalyFeatures) -> list[str]:
    reasons: list[str] = []
    if features.exp_minus_since_grad > 2:
        reasons.append(
            f"Claims {features.years_experience:.0f} years of experience but only "
            f"~{features.years_since_grad:.0f} years since graduation."
        )
    if features.years_experience > 45:
        reasons.append("Unusually high claimed years of experience.")
    if features.career_span > features.years_experience + 12 and features.years_experience > 0:
        reasons.append("Career timeline spans far longer than the stated experience (possible gaps).")
    return reasons


def detect_anomalies(parsed) -> AnomalyReport:
    """Run anomaly detection on a parsed resume and explain the verdict."""
    features = compute_features(parsed)
    model = _load_model()
    vector = [features.to_vector()]
    is_anomaly = int(model.predict(vector)[0]) == -1
    score = float(model.decision_function(vector)[0])  # lower = more anomalous

    reasons = _rule_reasons(features)
    if is_anomaly and not reasons:
        reasons.append("Resume feature profile is statistically unusual compared to typical resumes.")

    # If rules fired, treat as anomaly even when the forest is borderline.
    is_anomaly = is_anomaly or bool(reasons)

    return AnomalyReport(
        is_anomaly=bool(is_anomaly),
        score=round(score, 4),
        reasons=reasons,
        features=features,
    )


if __name__ == "__main__":
    # Standalone demo.  python -m ml.anomaly_detector
    from parsers.resume_parser import ParsedResume

    normal = ParsedResume(
        raw_text="x",
        years_experience=5,
        graduation_year=2018,
        detected_years=[2016, 2018, 2020, 2024],
    )
    suspicious = ParsedResume(
        raw_text="x",
        years_experience=20,
        graduation_year=2022,
        detected_years=[2022, 2024],
    )
    for label, resume in [("normal", normal), ("suspicious", suspicious)]:
        report = detect_anomalies(resume)
        print(f"[{label}] anomaly={report.is_anomaly} score={report.score}")
        for reason in report.reasons:
            print(f"    - {reason}")
