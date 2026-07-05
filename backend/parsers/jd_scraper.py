"""Job-description scraper (Adzuna API + BeautifulSoup fallback).

The JD corpus is already seeded with dummy postings, so this module is a
thin, self-contained client that CAN pull fresh postings from the free Adzuna
API when credentials are supplied. If no credentials are configured it raises a
clear, catchable error instead of failing obscurely — callers (the JD ingestion
agent) treat that as "nothing new to ingest".

When the API is unavailable (or you just have a job posting URL), the
``fetch_jd_from_url`` fallback fetches the page and extracts its visible text
with BeautifulSoup.

Adzuna free tier: https://developer.adzuna.com/
Set ADZUNA_APP_ID and ADZUNA_APP_KEY in the environment to enable live fetches.
"""

from __future__ import annotations

import os

import requests
from pydantic import BaseModel

ADZUNA_BASE = "https://api.adzuna.com/v1/api/jobs"


class ScrapedJob(BaseModel):
    """A normalised job posting ready to be inserted into ``jd_corpus``."""

    role_title: str
    seniority: str | None = None
    source: str = "adzuna"
    raw_text: str


class JDScrapeError(RuntimeError):
    """Raised when live JD scraping cannot be performed."""


def _infer_seniority(title: str, description: str) -> str:
    """Cheap keyword heuristic for tagging seniority on scraped postings."""
    blob = f"{title} {description}".lower()
    if any(k in blob for k in ("senior", "lead", "principal", "staff", "sr.")):
        return "senior"
    if any(k in blob for k in ("junior", "entry", "graduate", "intern")):
        return "junior"
    return "mid"


def fetch_adzuna_jobs(
    role: str,
    country: str = "gb",
    results_per_page: int = 10,
    max_pages: int = 1,
) -> list[ScrapedJob]:
    """Fetch job postings for a role from Adzuna.

    Args:
        role: Search term, e.g. "data scientist".
        country: Adzuna country code (gb, us, ...).
        results_per_page: Postings per page (Adzuna caps this).
        max_pages: Number of pages to walk.

    Raises:
        JDScrapeError: if credentials are missing or the API call fails.
    """
    app_id = os.getenv("ADZUNA_APP_ID", "").strip()
    app_key = os.getenv("ADZUNA_APP_KEY", "").strip()
    if not app_id or not app_key:
        raise JDScrapeError(
            "ADZUNA_APP_ID / ADZUNA_APP_KEY are not set. The corpus is already "
            "seeded with sample JDs, so live scraping is optional."
        )

    jobs: list[ScrapedJob] = []
    for page in range(1, max_pages + 1):
        url = f"{ADZUNA_BASE}/{country}/search/{page}"
        params = {
            "app_id": app_id,
            "app_key": app_key,
            "results_per_page": results_per_page,
            "what": role,
            "content-type": "application/json",
        }
        try:
            resp = requests.get(url, params=params, timeout=20)
            resp.raise_for_status()
            payload = resp.json()
        except (requests.RequestException, ValueError) as exc:
            raise JDScrapeError(f"Adzuna request failed: {exc}") from exc

        for item in payload.get("results", []):
            title = item.get("title", "").strip()
            description = item.get("description", "").strip()
            if not title or not description:
                continue
            jobs.append(
                ScrapedJob(
                    role_title=title,
                    seniority=_infer_seniority(title, description),
                    source="adzuna",
                    raw_text=f"{title}\n\n{description}",
                )
            )
    return jobs


def fetch_jd_from_url(url: str, role_title: str | None = None) -> ScrapedJob:
    """Fallback: fetch a single job posting URL and extract its text via BeautifulSoup.

    Useful when the Adzuna API is unavailable but you have a direct link to a
    posting. Strips scripts/styles and collapses whitespace into clean text.
    """
    from bs4 import BeautifulSoup

    try:
        resp = requests.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0 (compatible; JDScraper/1.0)"})
        resp.raise_for_status()
    except requests.RequestException as exc:
        raise JDScrapeError(f"Could not fetch {url}: {exc}") from exc

    soup = BeautifulSoup(resp.text, "html.parser")
    for tag in soup(["script", "style", "noscript", "header", "footer", "nav"]):
        tag.decompose()

    title = role_title or (soup.title.get_text(strip=True) if soup.title else "Job posting")
    text = " ".join(soup.get_text(separator=" ").split())
    if len(text) < 50:
        raise JDScrapeError(f"No usable text extracted from {url}.")

    return ScrapedJob(
        role_title=title,
        seniority=_infer_seniority(title, text),
        source="url",
        raw_text=f"{title}\n\n{text[:8000]}",
    )


if __name__ == "__main__":
    # Standalone demo — will explain itself if no Adzuna credentials are set.
    #   python -m parsers.jd_scraper
    try:
        results = fetch_adzuna_jobs("data scientist", results_per_page=5)
        print(f"Fetched {len(results)} postings from Adzuna.")
        for job in results[:3]:
            print(f"- [{job.seniority}] {job.role_title}")
    except JDScrapeError as exc:
        print("JD scraping skipped:", exc)
