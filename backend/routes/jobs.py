from collections import Counter

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile

from models.schemas import (
    ApplicationPackResponse,
    CoverLetterRequest,
    CoverLetterResponse,
    DiscoverResult,
    Job,
    JobSourceCount,
    MatchedJob,
    PaginatedJobs,
    ParsedResumeData,
    ResumeProfile,
    ResumeProfileUpdate,
    ResumeTextRequest,
    ResumeTextResponse,
)
from services.application_pack import (
    MAX_JOB_DESCRIPTION_CHARS,
    MAX_RESUME_CHARS,
    ApplicationGenerationError,
    GeminiConfigurationError,
    GeminiRateLimitError,
    LatexCompilerUnavailable,
    build_application_pack,
)
from services.cover_letter import build_cover_letter
from services.job_discovery import discover_all_jobs
from services.job_store import is_worldwide, job_store
from services.rate_limit import RateLimiter
from services.resume_service import (
    MAX_RESUME_BYTES,
    SUPPORTED_RESUME_EXTENSIONS,
    calculate_match_score,
    extract_resume_text,
    parse_resume_text,
)

router = APIRouter(prefix="/api/jobs", tags=["jobs"])
APPLICATION_PACK_LIMITER = RateLimiter(max_calls=5, window_seconds=600)


async def _extract_uploaded_resume(file: UploadFile) -> tuple[str, str]:
    filename = file.filename
    if not filename:
        raise HTTPException(status_code=400, detail="No file provided")
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in SUPPORTED_RESUME_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Only PDF, DOCX, and text files are supported")

    content = await file.read(MAX_RESUME_BYTES + 1)
    if len(content) > MAX_RESUME_BYTES:
        raise HTTPException(status_code=400, detail="File too large. Maximum size is 5MB.")
    try:
        text = extract_resume_text(ext, content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not text.strip():
        raise HTTPException(status_code=400, detail="Could not extract text from file")
    if len(text) > MAX_RESUME_CHARS:
        raise HTTPException(
            status_code=400,
            detail=f"Extracted resume text exceeds the {MAX_RESUME_CHARS:,}-character limit",
        )
    return filename, text


@router.get("/", response_model=PaginatedJobs)
async def list_jobs(
    remote_only: bool | None = Query(default=None, description="Filter remote jobs only"),
    worldwide_only: bool | None = Query(default=None, description="Filter jobs open worldwide (work from Ethiopia)"),
    search_query: str | None = Query(default=None, description="Search by title, company, or skills"),
    hide_applied: bool | None = Query(default=None, description="Exclude jobs already marked as applied"),
    applied_only: bool | None = Query(default=None, description="Return only jobs marked as applied"),
    offset: int = Query(default=0, ge=0, description="Number of records to skip"),
    limit: int = Query(default=20, ge=1, le=100, description="Max records to return"),
):
    """List and filter jobs."""
    items, total = job_store.search(
        remote_only=remote_only,
        worldwide_only=worldwide_only,
        search_query=search_query,
        hide_applied=hide_applied,
        applied_only=applied_only,
        offset=offset,
        limit=limit,
    )
    return PaginatedJobs(
        items=[Job(**j) for j in items],
        total=total,
        offset=offset,
        limit=limit,
    )


@router.get("/matched", response_model=list[MatchedJob])
async def list_matched_jobs(
    limit: int = Query(default=20, ge=1, le=100, description="Max records to return"),
    offset: int = Query(default=0, ge=0, description="Number of records to skip"),
    worldwide_only: bool | None = Query(default=None, description="Filter jobs open worldwide"),
):
    """List jobs matched against uploaded resume, sorted by match score."""
    resume = job_store.get_resume()
    if not resume:
        raise HTTPException(status_code=404, detail="No resume uploaded. Upload a resume first.")

    matched = []
    for job in job_store.get_all():
        if worldwide_only and not is_worldwide(job):
            continue
        score, matched_skills = calculate_match_score(job, resume)
        if score > 0:
            matched.append(
                MatchedJob(
                    job=Job(**job),
                    match_score=score,
                    matched_skills=matched_skills,
                )
            )

    matched.sort(key=lambda m: m.match_score, reverse=True)
    return matched[offset : offset + limit]


@router.get("/sources", response_model=list[JobSourceCount])
async def get_source_counts():
    """Return the number of stored jobs from each source."""
    counts = Counter(job.get("source_type") or "unknown" for job in job_store.get_all())
    return [
        JobSourceCount(source_type=source_type, job_count=job_count)
        for source_type, job_count in sorted(counts.items())
    ]


@router.get("/{job_id}", response_model=Job)
async def get_job(job_id: str):
    """Get a job by ID."""
    job = job_store.get_by_id(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return Job(**job)


@router.post("/{job_id}/apply", response_model=Job)
async def mark_job_applied(job_id: str):
    """Mark a job as applied to (idempotent)."""
    job = job_store.set_applied(job_id, applied=True)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return Job(**job)


@router.delete("/{job_id}/apply", response_model=Job)
async def unmark_job_applied(job_id: str):
    """Clear the applied flag on a job (idempotent)."""
    job = job_store.set_applied(job_id, applied=False)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return Job(**job)


@router.post("/cover-letter", response_model=CoverLetterResponse)
async def draft_cover_letter(payload: CoverLetterRequest):
    """Draft a cover letter for a job (looked up by id or application URL).

    The draft is built from the stored resume plus the requirement bullets the
    client already extracted from the posting description.
    """
    if payload.job_id:
        job = job_store.get_by_id(payload.job_id)
    else:
        job = job_store.find_by_url(payload.url or "")
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    resume = job_store.get_resume()
    if not resume:
        raise HTTPException(status_code=400, detail="Upload a resume first")

    text, matched = build_cover_letter(
        job,
        resume,
        name=payload.name,
        requirements=payload.requirements,
    )
    return CoverLetterResponse(text=text, job_id=job["id"], matched_skills=matched)


@router.post("/{job_id}/application-pack", response_model=ApplicationPackResponse)
async def generate_application_pack(
    job_id: str,
    request: Request,
    file: UploadFile | None = File(default=None),
    consent: bool = Form(...),
    applicant_name: str | None = Form(default=None, max_length=120),
    resume_text: str | None = Form(default=None, max_length=MAX_RESUME_CHARS),
):
    """Generate tailored documents from reviewed resume text after explicit consent.

    Text may come from the saved profile or a one-time file extraction; generation does
    not persist edited text or generated documents.
    """
    if not consent:
        raise HTTPException(
            status_code=400,
            detail="Consent is required before sending resume text to Google Gemini",
        )

    client_ip = request.client.host if request.client else "unknown"
    if not APPLICATION_PACK_LIMITER.check(client_ip):
        raise HTTPException(
            status_code=429,
            detail="Application document generation is rate limited. Try again later.",
        )

    job = job_store.get_by_id(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    if file is not None and resume_text is not None:
        raise HTTPException(status_code=400, detail="Provide either resume text or a file, not both")
    if file is not None:
        _, resume_text = await _extract_uploaded_resume(file)
    elif resume_text is not None:
        resume_text = resume_text.strip()
    else:
        raise HTTPException(status_code=400, detail="Provide a saved resume text or upload a file")
    if not resume_text:
        raise HTTPException(status_code=400, detail="Could not extract text from file")
    if len(job.get("description") or "") > MAX_JOB_DESCRIPTION_CHARS:
        raise HTTPException(
            status_code=400,
            detail=f"Job description exceeds the {MAX_JOB_DESCRIPTION_CHARS:,}-character generation limit",
        )

    try:
        result = await build_application_pack(resume_text, job, applicant_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except GeminiConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except LatexCompilerUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except GeminiRateLimitError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except ApplicationGenerationError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return ApplicationPackResponse(**result)


@router.post("/discover", response_model=DiscoverResult)
async def discover_jobs():
    """Trigger job discovery from all sources."""
    result = await discover_all_jobs()
    return DiscoverResult(
        message="Job discovery completed",
        new_jobs=result["new_jobs"],
        sources_checked=result["sources_checked"],
        errors=result["errors"],
    )


@router.post("/resume/extract", response_model=ResumeTextResponse)
async def extract_uploaded_resume(file: UploadFile = File(...)):
    """Extract editable text without persisting the uploaded document."""
    _, text = await _extract_uploaded_resume(file)
    return ResumeTextResponse(raw_text=text)


@router.post("/resume/parse", response_model=ParsedResumeData)
async def parse_resume_profile(payload: ResumeTextRequest):
    """Re-run local profile extraction on reviewed text without persisting it."""
    return ParsedResumeData(**parse_resume_text(payload.raw_text))


@router.post("/resume", response_model=ResumeProfile)
async def upload_resume(file: UploadFile = File(...)):
    """Upload and parse a resume file."""
    filename, text = await _extract_uploaded_resume(file)
    parsed = parse_resume_text(text)
    resume = job_store.store_resume(
        filename=filename,
        raw_text=text,
        **parsed,
    )
    return resume


@router.get("/resume/profile", response_model=ResumeProfile | None)
async def get_resume_profile():
    """Get the current resume profile."""
    return job_store.get_resume()


@router.put("/resume/profile", response_model=ResumeProfile)
async def update_resume_profile(payload: ResumeProfileUpdate):
    """Save user-reviewed resume text and parsed fields."""
    resume = job_store.update_resume_profile(**payload.model_dump())
    if resume is None:
        raise HTTPException(status_code=404, detail="No resume profile to update")
    return resume
