import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.requests import Request

import env_loader  # noqa: F401  # loads backend/.env before config is read

try:
    import truststore

    # Verify TLS against the system trust store (corporate proxies, Windows store).
    truststore.inject_into_ssl()
except (ImportError, OSError):  # pragma: no cover - optional platform support
    pass
from mcp_server import mcp_http_app, mcp_server
from routes.jobs import router as jobs_router
from services.rate_limit import RateLimiter

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
MCP_RATE_LIMITER = RateLimiter(max_calls=120, window_seconds=60)

DEFAULT_CORS_ORIGINS = (
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "https://dot-match.vercel.app",
)


def cors_origins() -> list[str]:
    """Browser origins allowed to call the API. Override with DOTMATCH_CORS_ORIGINS (comma separated, or *)."""
    configured = os.environ.get("DOTMATCH_CORS_ORIGINS", "").strip()
    if configured == "*":
        return ["*"]
    if configured:
        return [origin.strip() for origin in configured.split(",") if origin.strip()]
    return list(DEFAULT_CORS_ORIGINS)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting DotMatch backend")
    logger.info("CORS origins: %s", ", ".join(cors_origins()))
    async with mcp_server.session_manager.run():
        yield


app = FastAPI(
    title="DotMatch",
    version="1.0.0",
    description="Remote software engineering jobs aggregated from multiple sources",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins(),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(jobs_router)


@app.get("/health")
async def health_check():
    return {"status": "healthy", "version": "1.0.0"}


@app.middleware("http")
async def limit_public_mcp_requests(request: Request, call_next):
    if request.url.path == "/mcp":
        client = request.client.host if request.client else "unknown"
        if not MCP_RATE_LIMITER.check(client):
            return JSONResponse(
                status_code=429,
                content={"detail": "MCP request limit exceeded. Try again shortly."},
            )
    return await call_next(request)


# The mounted MCP application is deliberately public and read-only. Add it last so
# the existing API and health routes remain reachable.
app.mount("/", mcp_http_app)
