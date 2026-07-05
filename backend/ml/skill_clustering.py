"""Skill clustering (KMeans) + 2D projection (PCA).

Embeds each extracted resume skill individually with the local MiniLM model,
groups them with KMeans (no hardcoded taxonomy — categories emerge from the
embedding geometry), and projects the embeddings to 2D with PCA for the
frontend scatter plot.
"""

from __future__ import annotations

from pydantic import BaseModel
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA

from rag.embedder import get_embedder


class SkillPoint(BaseModel):
    """One skill positioned in 2D and assigned to a cluster."""

    skill: str
    cluster_id: int
    x: float
    y: float


class ClusterSummary(BaseModel):
    """The skills belonging to a single cluster."""

    cluster_id: int
    skills: list[str]


def _dedupe(skills: list[str]) -> list[str]:
    seen: dict[str, None] = {}
    for skill in skills:
        s = (skill or "").strip()
        if s and s.lower() not in {k.lower() for k in seen}:
            seen[s] = None
    return list(seen.keys())


def cluster_skills(
    skills: list[str], n_clusters: int = 4, random_state: int = 42
) -> tuple[list[SkillPoint], list[ClusterSummary]]:
    """Cluster and project skills.

    Returns a list of `SkillPoint` (skill, cluster_id, x, y) plus a per-cluster
    summary. Handles the small-input edge cases (0, 1, or few skills) gracefully.
    """
    skills = _dedupe(skills)
    if not skills:
        return [], []
    if len(skills) == 1:
        point = SkillPoint(skill=skills[0], cluster_id=0, x=0.0, y=0.0)
        return [point], [ClusterSummary(cluster_id=0, skills=skills)]

    embeddings = get_embedder().embed(skills)
    n_samples = len(skills)

    k = max(1, min(n_clusters, n_samples))
    kmeans = KMeans(n_clusters=k, random_state=random_state, n_init=10)
    labels = kmeans.fit_predict(embeddings)

    n_components = 2 if min(n_samples, embeddings.shape[1]) >= 2 else 1
    coords = PCA(n_components=n_components, random_state=random_state).fit_transform(embeddings)

    points: list[SkillPoint] = []
    for i, skill in enumerate(skills):
        x = float(coords[i, 0])
        y = float(coords[i, 1]) if n_components == 2 else 0.0
        points.append(SkillPoint(skill=skill, cluster_id=int(labels[i]), x=x, y=y))

    grouped: dict[int, list[str]] = {}
    for point in points:
        grouped.setdefault(point.cluster_id, []).append(point.skill)
    summaries = [ClusterSummary(cluster_id=cid, skills=sk) for cid, sk in sorted(grouped.items())]

    return points, summaries


if __name__ == "__main__":
    # Standalone demo — runs locally.  python -m ml.skill_clustering
    sample_skills = [
        "Python", "Java", "SQL", "Scala",
        "TensorFlow", "PyTorch", "scikit-learn", "Keras",
        "AWS", "Docker", "Kubernetes", "Terraform",
        "communication", "leadership", "mentoring", "stakeholder management",
    ]
    points, summaries = cluster_skills(sample_skills, n_clusters=4)
    print(f"clustered {len(points)} skills into {len(summaries)} groups\n")
    for summary in summaries:
        print(f"cluster {summary.cluster_id}: {', '.join(summary.skills)}")
    print("\nsample points (skill -> x, y):")
    for p in points[:4]:
        print(f"  {p.skill:<14} c{p.cluster_id}  ({p.x:+.3f}, {p.y:+.3f})")
