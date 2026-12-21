from pydantic import BaseModel, ConfigDict, Field, field_validator


class Company(BaseModel):
    name: str


class Job(BaseModel):
    id: str
    title: str
    company: Company | None = None
    location: str | None = None
    remote: bool = False
    salary_min: int | None = None
    salary_max: int | None = None
    url: str | None = None
    description: str | None = None
    skills: list[str] = []
    experience_level: str | None = None
    employment_type: str | None = None
    source_type: str | None = None
    posted_at: str | None = None
    deadline: str | None = None
    applied_at: str | None = None
    created_at: str = ""

    @field_validator("salary_min", "salary_max", mode="before")
    @classmethod
    def coerce_salary_to_int(cls, value: object) -> object:
        """Round decimal salaries to whole dollars.

        Sources such as remotejobs.org hand back user-typed values like ``2.5``.
        Without this, one such row makes ``Job(**job)`` raise and every endpoint
        that serializes jobs (matched, search) returns HTTP 500.
        """
        if isinstance(value, float):
            return int(round(value))
        return value


class PaginatedJobs(BaseModel):
    items: list[Job]
    total: int
    offset: int
    limit: int


class DiscoverResult(BaseModel):
    message: str
    new_jobs: int
    sources_checked: int
    errors: list[str]


class JobSourceCount(BaseModel):
    source_type: str
    job_count: int


class ResumeProfile(BaseModel):
    id: str
    filename: str
    raw_text: str
    skills: list[str]
    job_titles: list[str]
    experience_years: float | None
    education: list[str]
    created_at: str


class ResumeProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    raw_text: str = Field(min_length=1, max_length=30_000)
    skills: list[str] = Field(max_length=25)
    job_titles: list[str] = Field(max_length=8)
    experience_years: float | None = Field(default=None, ge=0, le=50)
    education: list[str] = Field(max_length=5)

    @field_validator("raw_text")
    @classmethod
    def require_resume_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Resume text cannot be empty")
        return cleaned

    @field_validator("skills", "job_titles", "education")
    @classmethod
    def normalize_profile_items(cls, values: list[str]) -> list[str]:
        return list(dict.fromkeys(value.strip() for value in values if value.strip()))


class ResumeTextRequest(BaseModel):
    raw_text: str = Field(min_length=1, max_length=30_000)

    @field_validator("raw_text")
    @classmethod
    def require_resume_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Resume text cannot be empty")
        return cleaned


class ParsedResumeData(BaseModel):
    skills: list[str]
    job_titles: list[str]
    experience_years: float | None
    education: list[str]


class ResumeTextResponse(BaseModel):
    raw_text: str


class CoverLetterRequest(BaseModel):
    job_id: str | None = None
    url: str | None = None
    name: str | None = None
    requirements: list[str] = Field(default_factory=list)


class CoverLetterResponse(BaseModel):
    text: str
    job_id: str
    matched_skills: list[str]


class ApplicationPackResponse(BaseModel):
    resume_latex: str
    cover_letter_latex: str
    resume_pdf_base64: str
    cover_letter_pdf_base64: str
    matched_job_skills: list[str]
    unmatched_job_skills: list[str]
    review_note: str


class MatchedJob(BaseModel):
    job: Job
    match_score: int
    matched_skills: list[str]
