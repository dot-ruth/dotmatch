"""Public, read-only MCP tool tests. Run: pytest from backend/."""

import pytest

import mcp_server
from services.job_store import JobStore


def _seed_store(tmp_path, monkeypatch):
    monkeypatch.setenv("DOTMATCH_SNAPSHOT", str(tmp_path / "snapshot.json"))
    store = JobStore()
    store.add_jobs(
        [
            {
                "title": "Backend Engineer",
                "company": {"name": "Acme"},
                "location": "Worldwide",
                "remote": True,
                "url": "https://example.com/jobs/1",
                "description": "<p>Build APIs with Python.</p>",
                "skills": ["python"],
                "applied_at": "2026-01-01",
                "source_type": "example",
            }
        ]
    )
    monkeypatch.setattr(mcp_server, "job_store", store)
    return store


def test_search_jobs_returns_only_public_read_fields(tmp_path, monkeypatch):
    _seed_store(tmp_path, monkeypatch)

    result = mcp_server.search_jobs(query="python", limit=10)

    assert result["total"] == 1
    assert result["items"][0]["id"] == "1"
    assert "applied_at" not in result["items"][0]
    assert "description" not in result["items"][0]


def test_get_job_includes_description_but_not_application_state(tmp_path, monkeypatch):
    _seed_store(tmp_path, monkeypatch)

    result = mcp_server.get_job("1")

    assert result["description"] == "Build APIs with Python."
    assert "applied_at" not in result
    assert result["description_truncated"] is False


def test_get_job_returns_not_found_error(tmp_path, monkeypatch):
    _seed_store(tmp_path, monkeypatch)

    with pytest.raises(ValueError, match="Job not found"):
        mcp_server.get_job("missing")


def test_mcp_host_allowlist_is_configurable(monkeypatch):
    monkeypatch.setenv("DOTMATCH_MCP_ALLOWED_HOSTS", "api.example.com,api.example.com:*")
    monkeypatch.setenv("DOTMATCH_MCP_ALLOWED_ORIGINS", "https://agent.example.com")

    security = mcp_server.transport_security()

    assert security.allowed_hosts == ["api.example.com", "api.example.com:*"]
    assert security.allowed_origins == ["https://agent.example.com"]
