"""Resume parser: PDF/DOCX -> structured JSON.

Pipeline:
    1. Extract raw text (pdfplumber for PDF, python-docx for DOCX).
    2. Run spaCy + PhraseMatcher over a skills/titles gazetteer, plus regex, to
       pull out skills, years of experience, education, and job titles.
    3. Return a `ParsedResume` with everything downstream ML needs.

The gazetteer is only used for *entity recognition* (finding which known
skills/titles appear). The skill *clustering* module deliberately avoids any
hardcoded taxonomy and derives categories from embeddings instead.
"""

from __future__ import annotations

import io
import re
from datetime import datetime
from functools import lru_cache

import spacy
from docx import Document
from pdfplumber import open as pdf_open
from pydantic import BaseModel, Field
from spacy.language import Language
from spacy.matcher import PhraseMatcher

# ---------------------------------------------------------------------------
# Gazetteers (used for detection, NOT for downstream category taxonomy)
# ---------------------------------------------------------------------------
SKILL_GAZETTEER: list[str] = [
    # languages
    "Python", "R", "Java", "Scala", "C++", "C#", "Go", "Rust", "SQL", "Julia",
    "JavaScript", "TypeScript", "MATLAB", "Bash", "Shell",
    # ml / ds libraries & concepts
    "scikit-learn", "sklearn", "TensorFlow", "PyTorch", "Keras", "XGBoost",
    "LightGBM", "Pandas", "NumPy", "SciPy", "Matplotlib", "Seaborn", "Plotly",
    "Hugging Face", "Transformers", "spaCy", "NLTK", "OpenCV",
    "machine learning", "deep learning", "natural language processing", "NLP",
    "computer vision", "reinforcement learning", "time series", "forecasting",
    "recommender systems", "A/B testing", "experimentation", "statistics",
    "hypothesis testing", "regression", "classification", "clustering",
    "feature engineering", "model deployment", "MLOps", "model monitoring",
    "LLM", "RAG", "prompt engineering", "fine-tuning", "embeddings",
    # data engineering / infra
    "Spark", "Hadoop", "Kafka", "Airflow", "dbt", "Snowflake", "BigQuery",
    "Redshift", "Databricks", "ETL", "data pipelines", "data warehousing",
    "Docker", "Kubernetes", "Terraform", "CI/CD", "Git", "Linux",
    # cloud
    "AWS", "Azure", "GCP", "Google Cloud", "SageMaker", "Vertex AI", "Lambda",
    "S3", "EC2",
    # databases
    "PostgreSQL", "MySQL", "MongoDB", "Redis", "Cassandra", "Elasticsearch",
    "pgvector", "vector database",
    # web / api
    "FastAPI", "Flask", "Django", "React", "Node.js", "REST", "GraphQL",
    "microservices",
    # bi / viz
    "Tableau", "Power BI", "Looker", "Excel",
    # soft skills
    "communication", "leadership", "stakeholder management", "mentoring",
    "collaboration", "problem solving", "project management", "agile", "scrum",
]

TITLE_GAZETTEER: list[str] = [
    "Data Scientist", "Senior Data Scientist", "Lead Data Scientist",
    "Machine Learning Engineer", "Senior Machine Learning Engineer",
    "ML Engineer", "AI Engineer", "Senior AI Engineer", "Applied Scientist",
    "Research Scientist", "Data Analyst", "Data Engineer",
    "Senior Data Engineer", "Software Engineer", "Senior Software Engineer",
    "Analytics Engineer", "MLOps Engineer", "Deep Learning Engineer",
    "NLP Engineer", "Computer Vision Engineer", "Research Engineer",
    "Business Intelligence Analyst", "Statistician", "Quantitative Analyst",
]

DEGREE_KEYWORDS = [
    "phd", "ph.d", "doctorate", "master", "m.s", "msc", "m.sc", "mba",
    "bachelor", "b.s", "bsc", "b.sc", "b.tech", "m.tech", "b.e", "m.e",
    "associate degree", "undergraduate", "postgraduate",
]

_YEARS_RE = re.compile(
    r"(\d{1,2})\s*\+?\s*(?:years|yrs|year)\b(?:\s+of)?(?:\s+experience)?",
    re.IGNORECASE,
)
_YEAR_RE = re.compile(r"\b(19|20)\d{2}\b")


class ResumeParseError(RuntimeError):
    """Raised when a resume cannot be read or contains no usable text."""


class ParsedResume(BaseModel):
    """Structured output of the resume parser."""

    raw_text: str
    skills: list[str] = Field(default_factory=list)
    years_experience: int = 0
    education: list[str] = Field(default_factory=list)
    titles: list[str] = Field(default_factory=list)
    # Extra signals used by the anomaly detector (kept optional / additive).
    graduation_year: int | None = None
    detected_years: list[int] = Field(default_factory=list)


@lru_cache
def _get_nlp() -> Language:
    """Load and cache the spaCy pipeline."""
    try:
        return spacy.load("en_core_web_sm")
    except OSError as exc:  # model not downloaded
        raise ResumeParseError(
            "spaCy model 'en_core_web_sm' is not installed. Run: "
            "python -m spacy download en_core_web_sm"
        ) from exc


@lru_cache
def _build_matcher(kind: str) -> tuple[PhraseMatcher, dict[str, str]]:
    """Build a lowercase PhraseMatcher for a gazetteer.

    Returns the matcher plus a map from lowercased phrase to its canonical
    (original-cased) form, so output stays clean regardless of resume casing.
    """
    nlp = _get_nlp()
    gazetteer = SKILL_GAZETTEER if kind == "skills" else TITLE_GAZETTEER
    matcher = PhraseMatcher(nlp.vocab, attr="LOWER")
    canonical: dict[str, str] = {}
    patterns = []
    for phrase in gazetteer:
        patterns.append(nlp.make_doc(phrase))
        canonical[phrase.lower()] = phrase
    matcher.add(kind, patterns)
    return matcher, canonical


# ---------------------------------------------------------------------------
# Text extraction
# ---------------------------------------------------------------------------
def extract_text_from_pdf(data: bytes) -> str:
    try:
        parts: list[str] = []
        with pdf_open(io.BytesIO(data)) as pdf:
            for page in pdf.pages:
                parts.append(page.extract_text() or "")
        return "\n".join(parts).strip()
    except Exception as exc:
        raise ResumeParseError(f"Failed to read PDF: {exc}") from exc


def extract_text_from_docx(data: bytes) -> str:
    try:
        document = Document(io.BytesIO(data))
        paragraphs = [p.text for p in document.paragraphs if p.text.strip()]
        # Include table cells (skills are often in tables).
        for table in document.tables:
            for row in table.rows:
                for cell in row.cells:
                    if cell.text.strip():
                        paragraphs.append(cell.text.strip())
        return "\n".join(paragraphs).strip()
    except Exception as exc:
        raise ResumeParseError(f"Failed to read DOCX: {exc}") from exc


def extract_text(data: bytes, filename: str) -> str:
    name = (filename or "").lower()
    if name.endswith(".pdf"):
        return extract_text_from_pdf(data)
    if name.endswith(".docx"):
        return extract_text_from_docx(data)
    if name.endswith(".doc"):
        raise ResumeParseError("Legacy .doc is not supported; please upload PDF or .docx.")
    raise ResumeParseError("Unsupported file type. Upload a PDF or DOCX resume.")


# ---------------------------------------------------------------------------
# Field extractors
# ---------------------------------------------------------------------------
def _match_gazetteer(text: str, kind: str) -> list[str]:
    nlp = _get_nlp()
    matcher, canonical = _build_matcher(kind)
    doc = nlp(text)
    found: set[str] = set()
    for _match_id, start, end in matcher(doc):
        span = doc[start:end]
        found.add(canonical.get(span.text.lower(), span.text))
    # Normalise a couple of common synonyms.
    if "sklearn" in {f.lower() for f in found}:
        found.discard("sklearn")
        found.add("scikit-learn")
    return sorted(found, key=str.lower)


def extract_skills(text: str) -> list[str]:
    return _match_gazetteer(text, "skills")


def extract_titles(text: str) -> list[str]:
    return _match_gazetteer(text, "titles")


def extract_years_experience(text: str) -> int:
    candidates = [int(m) for m in _YEARS_RE.findall(text)]
    plausible = [y for y in candidates if 0 < y <= 50]
    return max(plausible) if plausible else 0


def extract_education(text: str) -> list[str]:
    lines = re.split(r"[\n\r]+", text)
    education: list[str] = []
    for line in lines:
        low = line.lower()
        if any(kw in low for kw in DEGREE_KEYWORDS):
            cleaned = line.strip(" \t-•*")
            if cleaned and cleaned not in education:
                education.append(cleaned)
    return education[:10]


def extract_years(text: str) -> list[int]:
    now = datetime.now().year
    years = sorted({int(m.group()) for m in _YEAR_RE.finditer(text) if 1950 <= int(m.group()) <= now})
    return years


def _guess_graduation_year(education_lines: list[str]) -> int | None:
    now = datetime.now().year
    years: list[int] = []
    for line in education_lines:
        years.extend(int(m.group()) for m in _YEAR_RE.finditer(line) if 1950 <= int(m.group()) <= now)
    return max(years) if years else None


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------
def parse_resume(data: bytes, filename: str) -> ParsedResume:
    """Parse an uploaded resume file into a `ParsedResume`.

    Raises:
        ResumeParseError: for unsupported types, unreadable files, or resumes
            with no extractable text.
    """
    raw_text = extract_text(data, filename)
    if len(raw_text.strip()) < 30:
        raise ResumeParseError(
            "Could not extract meaningful text from the resume. If it is a "
            "scanned PDF (image only), please upload a text-based PDF or DOCX."
        )

    education = extract_education(raw_text)
    return ParsedResume(
        raw_text=raw_text,
        skills=extract_skills(raw_text),
        years_experience=extract_years_experience(raw_text),
        education=education,
        titles=extract_titles(raw_text),
        graduation_year=_guess_graduation_year(education),
        detected_years=extract_years(raw_text),
    )


if __name__ == "__main__":
    # Standalone demo — parses a synthetic in-memory DOCX so it needs no files.
    #   python -m parsers.resume_parser
    from docx import Document as _Doc

    buffer = io.BytesIO()
    doc = _Doc()
    for line in [
        "Jane Doe — Senior Data Scientist",
        "Summary: Data Scientist with 6 years of experience in machine learning.",
        "Skills: Python, scikit-learn, PyTorch, SQL, AWS, Spark, A/B testing, NLP.",
        "Experience: Machine Learning Engineer at Acme (2019-2024).",
        "Education: M.S. in Computer Science, Stanford University, 2018.",
        "B.S. in Statistics, UCLA, 2016.",
    ]:
        doc.add_paragraph(line)
    doc.save(buffer)

    parsed = parse_resume(buffer.getvalue(), "sample.docx")
    print("skills          :", parsed.skills)
    print("years_experience:", parsed.years_experience)
    print("titles          :", parsed.titles)
    print("education       :", parsed.education)
    print("graduation_year :", parsed.graduation_year)
    print("detected_years  :", parsed.detected_years)
