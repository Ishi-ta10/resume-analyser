"""Resume upload + parsing endpoint."""

from __future__ import annotations

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from db.supabase_client import get_supabase
from parsers.resume_parser import ResumeParseError, parse_resume

router = APIRouter(tags=["resume"])

MAX_RESUME_BYTES = 5 * 1024 * 1024  # 5 MB


class UploadResumeResponse(BaseModel):
    resume_id: str
    skills: list[str]
    years_experience: int
    titles: list[str]
    education: list[str]


@router.post("/upload-resume", response_model=UploadResumeResponse)
async def upload_resume(
    file: UploadFile = File(...),
    user_id: str | None = Form(default=None),
) -> UploadResumeResponse:
    """Parse a PDF/DOCX resume and persist it, returning its id + parsed fields.

    ``user_id`` is optional: when the frontend user is signed in via Supabase
    Auth it is passed so the resume is tied to that user; otherwise the resume
    is stored anonymously.
    """
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(data) > MAX_RESUME_BYTES:
        raise HTTPException(status_code=413, detail="Resume exceeds the 5 MB limit.")

    try:
        parsed = parse_resume(data, file.filename or "")
    except ResumeParseError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    row: dict = {"raw_text": parsed.raw_text, "parsed_json": parsed.model_dump()}
    if user_id:
        row["user_id"] = user_id

    try:
        client = get_supabase()
        inserted = client.table("resumes").insert(row).execute().data
    except RuntimeError as exc:  # missing Supabase credentials
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001 - surface DB errors as 503
        raise HTTPException(status_code=503, detail=f"Database error while saving resume: {exc}") from exc

    if not inserted:
        raise HTTPException(status_code=500, detail="Failed to store the resume.")

    return UploadResumeResponse(
        resume_id=inserted[0]["id"],
        skills=parsed.skills,
        years_experience=parsed.years_experience,
        titles=parsed.titles,
        education=parsed.education,
    )
