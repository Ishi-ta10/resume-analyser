"""Topic modeling over the JD corpus (scikit-learn NMF / LDA).

Discovers latent skill/topic themes across all `jd_chunks.chunk_text` without a
hand-written taxonomy, and can write the dominant topic of each chunk back to
`jd_chunks.topic_label`. NMF is the default because it tends to give crisper,
more interpretable topics on short TF-IDF chunks than LDA.
"""

from __future__ import annotations

from pydantic import BaseModel
from sklearn.decomposition import NMF, LatentDirichletAllocation
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer

from db.supabase_client import get_supabase

DEFAULT_N_TOPICS = 5
DEFAULT_METHOD = "nmf"


class TopicModelResult(BaseModel):
    """Topic-to-keyword mapping produced by fitting the model."""

    method: str
    n_topics: int
    topics: dict[int, list[str]]
    n_documents: int


def fetch_chunk_rows() -> list[dict]:
    """Fetch (id, chunk_text) for every JD chunk."""
    client = get_supabase()
    response = client.table("jd_chunks").select("id, chunk_text").execute()
    return response.data or []


def _make_vectorizer(method: str):
    common = dict(max_df=0.95, min_df=1, stop_words="english", max_features=1000)
    # LDA is a probabilistic model over raw counts; NMF works on TF-IDF.
    return CountVectorizer(**common) if method == "lda" else TfidfVectorizer(**common)


def _make_model(method: str, n_topics: int):
    if method == "lda":
        return LatentDirichletAllocation(
            n_components=n_topics, random_state=42, learning_method="batch"
        )
    return NMF(n_components=n_topics, random_state=42, init="nndsvda", max_iter=500)


def fit_topic_model(
    texts: list[str],
    n_topics: int = DEFAULT_N_TOPICS,
    method: str = DEFAULT_METHOD,
    top_n: int = 10,
) -> tuple[dict[int, list[str]], list[int]]:
    """Fit a topic model and return (topic_keywords, per-document topic labels)."""
    texts = [t for t in texts if t and t.strip()]
    if len(texts) < 2:
        raise ValueError("Need at least 2 non-empty documents to fit a topic model.")

    n_topics = max(2, min(n_topics, len(texts)))
    vectorizer = _make_vectorizer(method)
    doc_term = vectorizer.fit_transform(texts)
    model = _make_model(method, n_topics)
    doc_topic = model.fit_transform(doc_term)

    feature_names = vectorizer.get_feature_names_out()
    topics: dict[int, list[str]] = {}
    for topic_idx, component in enumerate(model.components_):
        top_indices = component.argsort()[::-1][:top_n]
        topics[topic_idx] = [str(feature_names[i]) for i in top_indices]

    labels = [int(row.argmax()) for row in doc_topic]
    return topics, labels


def update_topic_labels(
    n_topics: int = DEFAULT_N_TOPICS, method: str = DEFAULT_METHOD
) -> TopicModelResult:
    """Fit topics over all JD chunks and persist each chunk's dominant topic."""
    rows = fetch_chunk_rows()
    pairs = [(r["id"], r.get("chunk_text", "")) for r in rows if (r.get("chunk_text") or "").strip()]
    if len(pairs) < 2:
        raise ValueError("Not enough JD chunks in the database to model topics.")

    ids = [p[0] for p in pairs]
    texts = [p[1] for p in pairs]
    topics, labels = fit_topic_model(texts, n_topics=n_topics, method=method)

    client = get_supabase()
    for chunk_id, label in zip(ids, labels):
        client.table("jd_chunks").update({"topic_label": int(label)}).eq("id", chunk_id).execute()

    return TopicModelResult(
        method=method, n_topics=len(topics), topics=topics, n_documents=len(texts)
    )


if __name__ == "__main__":
    # Standalone demo. Tries the DB first, falls back to a synthetic mini-corpus
    # so it runs without credentials.  python -m ml.topic_model
    try:
        rows = fetch_chunk_rows()
        corpus = [r["chunk_text"] for r in rows if (r.get("chunk_text") or "").strip()]
        source = f"Supabase ({len(corpus)} chunks)"
    except Exception as exc:  # no creds / offline
        print("DB unavailable, using synthetic corpus:", exc)
        corpus = [
            "Design and deploy machine learning models using scikit-learn and PyTorch.",
            "Build scalable data pipelines with Spark, Airflow and Kafka on AWS.",
            "Develop REST APIs with FastAPI and containerise services using Docker.",
            "Run A/B tests and statistical experiments to drive product decisions.",
            "Fine-tune large language models and build RAG systems with embeddings.",
            "Provision cloud infrastructure on AWS with Terraform and Kubernetes.",
            "Perform feature engineering and train gradient boosting classifiers.",
            "Monitor models in production and implement MLOps best practices.",
        ]
        source = "synthetic"

    topics, labels = fit_topic_model(corpus, n_topics=4, method="nmf")
    print(f"source          : {source}")
    print(f"documents       : {len(corpus)}")
    for topic_id, keywords in topics.items():
        print(f"topic {topic_id}: {', '.join(keywords[:8])}")
