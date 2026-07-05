"""Local sentence-transformers embedder.

Wraps the `all-MiniLM-L6-v2` model (384-dim) used to embed the JD corpus, so
resume text and interview queries are embedded in the *same* vector space as
the stored `jd_chunks.embedding` column. The model is loaded lazily and cached
process-wide (it is a few hundred MB and takes a moment to initialise).

Embeddings are L2-normalised by default. Cosine ranking via pgvector's `<=>`
operator is invariant to query normalisation, but normalising keeps the vectors
consistent and makes any inner-product math well-behaved.
"""

from __future__ import annotations

from functools import lru_cache
from threading import Lock

import numpy as np
from sentence_transformers import SentenceTransformer

from config import get_settings

EMBEDDING_DIM = 384


class Embedder:
    """Thin, thread-safe wrapper around a SentenceTransformer model."""

    def __init__(self, model_name: str | None = None) -> None:
        self.model_name = model_name or get_settings().embedding_model
        self._model: SentenceTransformer | None = None
        self._lock = Lock()

    def _ensure_model(self) -> SentenceTransformer:
        if self._model is None:
            with self._lock:
                if self._model is None:
                    self._model = SentenceTransformer(self.model_name)
        return self._model

    def embed(self, texts: str | list[str], normalize: bool = True) -> np.ndarray:
        """Embed one or more texts into a (n, 384) float32 array."""
        if isinstance(texts, str):
            texts = [texts]
        # Drop empty strings defensively; the model errors on some empties.
        cleaned = [t if (t and t.strip()) else " " for t in texts]
        if not cleaned:
            return np.zeros((0, EMBEDDING_DIM), dtype=np.float32)
        model = self._ensure_model()
        vectors = model.encode(
            cleaned,
            normalize_embeddings=normalize,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return np.asarray(vectors, dtype=np.float32)

    def embed_query(self, text: str, normalize: bool = True) -> list[float]:
        """Embed a single query and return a plain Python list.

        The list form is what the Supabase `match_jd_chunks` RPC expects for its
        `query_embedding` argument (it is serialised to JSON).
        """
        if not text or not text.strip():
            return [0.0] * EMBEDDING_DIM
        return self.embed([text], normalize=normalize)[0].tolist()


@lru_cache
def get_embedder() -> Embedder:
    """Return a process-wide cached Embedder instance."""
    return Embedder()


if __name__ == "__main__":
    # Standalone demo — runs fully locally, no Supabase/Groq needed.
    #   python -m rag.embedder
    embedder = get_embedder()
    samples = [
        "Experienced Python developer skilled in scikit-learn and FastAPI.",
        "Built distributed data pipelines on AWS with Spark and Airflow.",
    ]
    vecs = embedder.embed(samples)
    print(f"model            : {embedder.model_name}")
    print(f"embeddings shape : {vecs.shape}  (expected (2, {EMBEDDING_DIM}))")
    print(f"L2 norm of row 0 : {np.linalg.norm(vecs[0]):.4f}  (expected ~1.0)")

    # Cosine similarity between the two (should be a moderate positive number).
    cos = float(vecs[0] @ vecs[1])
    print(f"cosine(sample0, sample1) : {cos:.4f}")
    print(f"query vector length      : {len(embedder.embed_query('data scientist'))}")
