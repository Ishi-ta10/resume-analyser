"""Helpers for locating trained model artifacts on disk.

Trained scikit-learn models are cached here so they are not retrained on every
process start. The directory is git-ignored (models are regenerated from data).
"""

from __future__ import annotations

from pathlib import Path

ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"


def artifact_path(name: str) -> Path:
    """Return the full path for an artifact file, creating the dir if needed."""
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    return ARTIFACTS_DIR / name
