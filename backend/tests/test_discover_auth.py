import time

from fastapi.testclient import TestClient

from main import app, cors_origins
from routes import jobs as jobs_routes
from services.rate_limit import RateLimiter

client = TestClient(app)


def _stub_discovery(monkeypatch) -> list[str]:
    calls: list[str] = []

    async def fake_discover() -> dict:
        calls.append("run")
        return {"new_jobs": 1, "sources_checked": 1, "errors": []}

    monkeypatch.setattr(jobs_routes, "discover_all_jobs", fake_discover)
    return calls


def test_discover_runs_without_token(monkeypatch):
    monkeypatch.delenv("DOTMATCH_DISCOVER_TOKEN", raising=False)
    calls = _stub_discovery(monkeypatch)

    response = client.post("/api/jobs/discover")

    assert response.status_code == 200
    assert response.json()["new_jobs"] == 1
    assert calls == ["run"]


def test_rate_limiter_window_expires():
    limiter = RateLimiter(max_calls=1, window_seconds=0.01)

    assert limiter.check("a") is True
    assert limiter.check("a") is False
    time.sleep(0.02)
    assert limiter.check("a") is True


def test_cors_allows_only_configured_origins():
    allowed = client.get("/health", headers={"Origin": "http://localhost:3000"})
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:3000"

    production = client.get("/health", headers={"Origin": "https://dot-match.vercel.app"})
    assert production.headers.get("access-control-allow-origin") == "https://dot-match.vercel.app"

    preflight = client.options(
        "/api/jobs/",
        headers={
            "Origin": "https://dot-match.vercel.app",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers.get("access-control-allow-origin") == "https://dot-match.vercel.app"

    blocked = client.get("/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in blocked.headers


def test_cors_origins_configuration(monkeypatch):
    assert "http://localhost:3000" in cors_origins()
    assert "https://dot-match.vercel.app" in cors_origins()

    monkeypatch.setenv("DOTMATCH_CORS_ORIGINS", "https://app.example, https://jobs.example")
    assert cors_origins() == ["https://app.example", "https://jobs.example"]

    monkeypatch.setenv("DOTMATCH_CORS_ORIGINS", "*")
    assert cors_origins() == ["*"]
