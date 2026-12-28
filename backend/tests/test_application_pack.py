"""Application document generation tests. Run: pytest from backend/."""

import asyncio
import base64
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from main import app
from models.schemas import ApplicationPackResponse
from routes import jobs as jobs_routes
from services import application_pack
from services.application_pack import (
    ApplicationContent,
    ExperienceItem,
    GeminiRateLimitError,
    LatexCompilationError,
    LatexCompilerUnavailable,
    build_application_pack,
    compile_latex_to_pdf,
    generate_application_content,
    render_cover_letter_latex,
    render_resume_latex,
)
from services.job_store import JobStore
from services.rate_limit import RateLimiter

client = TestClient(app)


def _content() -> ApplicationContent:
    return ApplicationContent(
        name="Ruth Doe",
        contact_lines=["ruth@example.com", "Addis Ababa"],
        target_title="Backend Engineer",
        summary="Backend engineer with Python experience.",
        skills=["Python", "FastAPI"],
        experience=[
            ExperienceItem(
                role="Engineer",
                company="A&B",
                dates="2021-present",
                location="Remote",
                bullets=["Built API services with 20% lower latency."],
            )
        ],
        education=[],
        additional_sections=[],
        cover_letter_greeting="Dear hiring team,",
        cover_letter_paragraphs=["I am applying for this role."],
        cover_letter_closing="Best,",
    )


def _fresh_store(tmp_path, monkeypatch):
    monkeypatch.setenv("DOTMATCH_SNAPSHOT", str(tmp_path / "snapshot.json"))
    store = JobStore()
    monkeypatch.setattr(jobs_routes, "job_store", store)
    monkeypatch.setattr(jobs_routes, "APPLICATION_PACK_LIMITER", RateLimiter(5, 600))
    return store


def _seed_job(store):
    store.add_jobs(
        [
            {
                "title": "Backend Engineer",
                "company": {"name": "Acme"},
                "location": "Worldwide",
                "remote": True,
                "url": "https://example.com/jobs/backend",
                "description": "Build APIs with Python and Kubernetes.",
                "skills": ["Python", "Kubernetes"],
            }
        ]
    )
    return store.get_all()[0]["id"]


def test_latex_documents_escape_text_and_use_single_column():
    content = _content()

    resume = render_resume_latex(content)
    letter = render_cover_letter_latex(content)

    assert r"\&" in resume
    assert r"\%" in resume
    assert r"\_" not in resume
    assert r"\begin{tabular}" not in resume
    assert r"\section*{Experience}" in resume
    assert r"\end{document}" in resume
    assert "Dear hiring team" in letter
    assert r"\end{document}" in letter


def test_application_pack_computes_job_skill_evidence(monkeypatch):
    async def fake_generate(_resume_text, _job, _applicant_name):
        return _content()

    async def fake_compile(_resume_latex, _letter_latex):
        return b"%PDF-1.4 resume", b"%PDF-1.4 letter"

    monkeypatch.setattr(application_pack, "generate_application_content", fake_generate)
    monkeypatch.setattr(application_pack, "compile_application_pdfs", fake_compile)
    job = {"skills": ["Python", "Kubernetes", "Go"], "description": ""}

    result = asyncio.run(build_application_pack("Python engineer at Google with FastAPI.", job))

    assert result["matched_job_skills"] == ["Python"]
    assert result["unmatched_job_skills"] == ["Kubernetes", "Go"]
    assert "Python" not in result["unmatched_job_skills"]
    assert base64.b64decode(result["resume_pdf_base64"]).startswith(b"%PDF-")


def test_compile_latex_runs_in_temporary_directory(monkeypatch):
    monkeypatch.setattr(application_pack, "_find_latex_compiler", lambda: "tectonic.exe")

    def fake_run(command, **kwargs):
        assert command[0] == "tectonic.exe"
        assert command[1] == "--untrusted"
        assert Path(kwargs["cwd"], "resume.tex").is_file()
        Path(kwargs["cwd"], "resume.pdf").write_bytes(b"%PDF-1.4 test")
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(application_pack.subprocess, "run", fake_run)

    assert compile_latex_to_pdf("valid latex", "resume") == b"%PDF-1.4 test"


def test_compile_latex_reports_missing_compiler(monkeypatch):
    def no_compiler():
        raise LatexCompilerUnavailable("No LaTeX compiler is installed")

    monkeypatch.setattr(application_pack, "_find_latex_compiler", no_compiler)

    with pytest.raises(LatexCompilerUnavailable, match="No LaTeX compiler"):
        compile_latex_to_pdf("source", "resume")


def test_compile_latex_reports_compiler_failure(monkeypatch):
    monkeypatch.setattr(application_pack, "_find_latex_compiler", lambda: "pdflatex.exe")
    monkeypatch.setattr(
        application_pack.subprocess,
        "run",
        lambda *_args, **_kwargs: SimpleNamespace(returncode=1),
    )

    with pytest.raises(LatexCompilationError, match="could not compile"):
        compile_latex_to_pdf("source", "resume")


def test_gemini_request_uses_backend_key_and_structured_output(monkeypatch):
    captured = {}
    content = _content().model_dump_json()

    class FakeResponse:
        is_error = False
        status_code = 200

        def json(self):
            return {"candidates": [{"content": {"parts": [{"text": content}]}}]}

    class FakeClient:
        def __init__(self, **_kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def post(self, url, headers, json):
            captured.update(url=url, headers=headers, payload=json)
            return FakeResponse()

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.setattr(application_pack.httpx, "AsyncClient", FakeClient)

    result = asyncio.run(
        generate_application_content(
            "Python engineer, Ruth Doe.",
            {"title": "Engineer", "company": {"name": "Acme"}, "description": "Python role"},
        )
    )

    assert result.name == "Ruth Doe"
    assert captured["url"].endswith("/models/gemini-3.1-flash-lite:generateContent")
    assert captured["headers"] == {"x-goog-api-key": "test-key"}
    assert captured["payload"]["generationConfig"]["responseMimeType"] == "application/json"


def test_gemini_errors_are_not_returned_as_drafts(monkeypatch):
    class ErrorResponse:
        is_error = True
        status_code = 429

    class FakeClient:
        def __init__(self, **_kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def post(self, *_args, **_kwargs):
            return ErrorResponse()

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(application_pack.httpx, "AsyncClient", FakeClient)

    with pytest.raises(GeminiRateLimitError, match="rate limit or quota"):
        asyncio.run(generate_application_content("resume", {"title": "Engineer"}))


def test_generation_endpoint_requires_consent_and_does_not_store_file(tmp_path, monkeypatch):
    store = _fresh_store(tmp_path, monkeypatch)
    job_id = _seed_job(store)

    no_consent = client.post(
        f"/api/jobs/{job_id}/application-pack",
        data={"consent": "false"},
        files={"file": ("resume.txt", b"Python engineer")},
    )
    assert no_consent.status_code == 400

    async def fake_build(_resume_text, _job, _name):
        return {
            "resume_latex": r"\documentclass{article}\begin{document}CV\end{document}",
            "cover_letter_latex": r"\documentclass{article}\begin{document}Letter\end{document}",
            "resume_pdf_base64": base64.b64encode(b"%PDF-1.4 cv").decode("ascii"),
            "cover_letter_pdf_base64": base64.b64encode(b"%PDF-1.4 letter").decode("ascii"),
            "matched_job_skills": ["Python"],
            "unmatched_job_skills": ["Kubernetes"],
            "review_note": "Review the documents.",
        }

    monkeypatch.setattr(jobs_routes, "build_application_pack", fake_build)
    response = client.post(
        f"/api/jobs/{job_id}/application-pack",
        data={"consent": "true", "applicant_name": "Ruth"},
        files={"file": ("resume.txt", b"Python engineer")},
    )

    assert response.status_code == 200, response.text
    assert ApplicationPackResponse.model_validate(response.json()).matched_job_skills == ["Python"]
    assert store.get_resume() is None


def test_generation_endpoint_accepts_reviewed_text_without_another_upload(tmp_path, monkeypatch):
    store = _fresh_store(tmp_path, monkeypatch)
    job_id = _seed_job(store)
    store.store_resume(
        filename="saved-cv.txt",
        raw_text="Saved CV content.",
        skills=["Python"],
        job_titles=["Engineer"],
        experience_years=None,
        education=[],
    )
    captured = {}

    async def fake_build(resume_text, _job, _name):
        captured["resume_text"] = resume_text
        return {
            "resume_latex": "CV",
            "cover_letter_latex": "Letter",
            "resume_pdf_base64": base64.b64encode(b"%PDF-1.4 cv").decode("ascii"),
            "cover_letter_pdf_base64": base64.b64encode(b"%PDF-1.4 letter").decode("ascii"),
            "matched_job_skills": [],
            "unmatched_job_skills": [],
            "review_note": "Review.",
        }

    monkeypatch.setattr(jobs_routes, "build_application_pack", fake_build)
    response = client.post(
        f"/api/jobs/{job_id}/application-pack",
        data={"consent": "true", "resume_text": "My corrected saved CV text."},
    )

    assert response.status_code == 200, response.text
    assert captured["resume_text"] == "My corrected saved CV text."
    assert store.get_resume()["raw_text"] == "Saved CV content."


def test_generation_endpoint_reports_missing_gemini_configuration(tmp_path, monkeypatch):
    store = _fresh_store(tmp_path, monkeypatch)
    job_id = _seed_job(store)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    response = client.post(
        f"/api/jobs/{job_id}/application-pack",
        data={"consent": "true"},
        files={"file": ("resume.txt", b"Python engineer")},
    )

    assert response.status_code == 503
    assert "not configured" in response.json()["detail"]
    assert "Set GEMINI_API_KEY" in response.json()["detail"]


def test_generation_endpoint_reports_gemini_quota_limit(tmp_path, monkeypatch):
    store = _fresh_store(tmp_path, monkeypatch)
    job_id = _seed_job(store)

    async def rate_limited_build(*_args):
        raise application_pack.GeminiRateLimitError("Gemini quota reached.")

    monkeypatch.setattr(jobs_routes, "build_application_pack", rate_limited_build)
    response = client.post(
        f"/api/jobs/{job_id}/application-pack",
        data={"consent": "true", "resume_text": "Reviewed resume text."},
    )

    assert response.status_code == 429
    assert response.json()["detail"] == "Gemini quota reached."


def test_generation_endpoint_is_rate_limited(tmp_path, monkeypatch):
    store = _fresh_store(tmp_path, monkeypatch)
    job_id = _seed_job(store)
    monkeypatch.setattr(jobs_routes, "APPLICATION_PACK_LIMITER", RateLimiter(1, 600))

    async def fake_build(_resume_text, _job, _name):
        return {
            "resume_latex": "CV",
            "cover_letter_latex": "Letter",
            "resume_pdf_base64": base64.b64encode(b"%PDF-1.4 cv").decode("ascii"),
            "cover_letter_pdf_base64": base64.b64encode(b"%PDF-1.4 letter").decode("ascii"),
            "matched_job_skills": [],
            "unmatched_job_skills": [],
            "review_note": "Review.",
        }

    monkeypatch.setattr(jobs_routes, "build_application_pack", fake_build)
    payload = {
        "data": {"consent": "true"},
        "files": {"file": ("resume.txt", b"Python engineer")},
    }

    first = client.post(f"/api/jobs/{job_id}/application-pack", **payload)
    second = client.post(f"/api/jobs/{job_id}/application-pack", **payload)

    assert first.status_code == 200
    assert second.status_code == 429
