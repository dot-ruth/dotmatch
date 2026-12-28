# DotMatch

Software engineering jobs aggregated from 27 sources into one place.

## What it does

DotMatch scrapes job listings from 27 sources (job boards, RSS feeds, and company career pages) and displays them in a clean, searchable interface. No login required — just click "Discover Jobs" and browse.

**Job Sources:**
- RemoteOK
- We Work Remotely
- Remotive
- Arbeitnow
- Jobicy
- Findwork
- DevJobsScanner
- Himalayas
- FreeHire
- RemoteJobs.org
- JobsBase
- Lever
- Ashby
- Torre
- HN Hiring
- WellFound
- Talentmate
- Cord
- Jobgether
- YO AI Labs
- Adzzat
- SME Careers
- Terac
- ZipRecruiter
- SWE List
- Jooble
- Jobright

Jobs are filtered toward software engineering roles; rare non-dev strays from source tags can slip through. AI-training boards (YO AI Labs, Adzzat, SME Careers, Terac) are filtered to technical and AI-evaluation tasks.

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.12, FastAPI, httpx |
| Frontend | Next.js 15, React 19, TypeScript, Tailwind CSS |
| Agent access | MCP Python SDK, Streamable HTTP |
| Application documents | Gemini API, LaTeX source, compiled PDFs |

**No database or Redis required.** Gemini generation is optional and requires a
server-side API key; public MCP tools expose job listings only.

## Project Structure

```
dotmatch/
├── backend/
│   ├── main.py              # FastAPI app, CORS, router
│   ├── adapters/            # Job source scrapers
│   │   ├── remoteok.py
│   │   ├── weworkremotely.py
│   │   ├── remotive.py
│   │   ├── arbeitnow.py
│   │   └── jobicy.py
│   ├── services/
│   │   ├── job_store.py     # Job storage with JSON snapshot persistence
│   │   ├── rate_limit.py    # Sliding-window request limiter
│   │   └── job_discovery.py # Orchestrates all adapters
│   ├── models/
│   │   └── schemas.py       # Pydantic response models
│   └── routes/
│       └── jobs.py          # API endpoints
├── frontend/
│   └── src/
│       ├── app/
│       │   ├── layout.tsx
│       │   ├── page.tsx
│       │   └── (dashboard)/
│       │       ├── layout.tsx
│       │       ├── dashboard/page.tsx
│       │       └── jobs/
│       │           ├── page.tsx
│       │           └── [id]/page.tsx
│   ├── components/
│   │   └── Logo, Button, Card, Badge, JobCard, MatchScore, FileUpload, Reveal
│   └── lib/
│       ├── api.ts       # API client
│       ├── fonts.ts     # Shared typeface
│       └── sources.ts   # Job board list
```

## Local Development

### Prerequisites

- Python 3.12+
- Node.js 20+

### Setup

```bash
# Install backend dependencies (runtime + dev tooling)
pip install -r backend/requirements.txt -r backend/requirements-dev.txt

# Install frontend dependencies
cd frontend
npm install
cd ..

# Start backend (terminal 1) — serves http://localhost:8001
cd backend
python -m uvicorn main:app --reload --port 8001

# Start frontend (terminal 2)
cd frontend
npm run dev
```

Or use the Makefile: `make install`, then `make dev-backend` (port 8001) and
`make dev-frontend` (port 3000). The frontend reads `NEXT_PUBLIC_API_URL` from
`frontend/.env.local` and falls back to `http://localhost:8001`.

### Checks

```bash
make test       # pytest (backend)
make lint       # ruff check + ruff format check + eslint + tsc
make lint-fix   # ruff --fix + ruff format
make typecheck  # mypy (backend)
```

`ruff format` skips the hand-packed keyword tables (`job_store.py`, `resume_service.py`, and a few adapters — see `backend/ruff.toml`) so those grids stay readable; everything else is formatter-enforced. ESLint runs on the whole `frontend/` tree via `npm run lint`.

## Configuration

Everything is optional — local dev works with the defaults. For local runs the
backend also reads `backend/.env` (`KEY=VALUE` lines, optional quotes) and fills
in any variables the real environment has not already set, so a Git-ignored
`backend/.env` can hold `GEMINI_API_KEY`; real environment variables always win.


| Variable | Where | Default | Purpose |
|----------|-------|---------|---------|
| `NEXT_PUBLIC_API_URL` | frontend | `http://localhost:8001` | Backend base URL |
| `NEXT_PUBLIC_DISCOVER_TOKEN` | frontend | unset | Sent as `X-Discover-Token` when discovery requires a secret |
| `DOTMATCH_CORS_ORIGINS` | backend | `http://localhost:3000,http://127.0.0.1:3000,https://dot-match.vercel.app` | Browser origins allowed to call the API (comma separated, or `*`) |
| `DOTMATCH_DISCOVER_TOKEN` | backend | unset | When set, `POST /api/jobs/discover` requires this secret (`X-Discover-Token`); when unset, discovery only accepts requests from `127.0.0.1`/`::1` |
| `DOTMATCH_SNAPSHOT` | backend | `backend/data/store.json` | Where the job/resume snapshot is written |
| `JOOBLE_API_KEY` | backend | unset | Jooble API key; when unset the Jooble source is skipped |
| `GEMINI_API_KEY` | backend | unset | Enables consent-based CV and cover-letter generation |
| `GEMINI_MODEL` | backend | `gemini-3.1-flash-lite` | Gemini model used for application document generation |
| `LATEX_COMPILER` | backend | auto-detect | Optional compiler executable/path; otherwise tries Tectonic, pdfLaTeX, XeLaTeX, then LuaLaTeX |
| `DOTMATCH_MCP_ALLOWED_HOSTS` | backend | localhost only | Comma-separated MCP Host allowlist; set the deployed API hostname |
| `DOTMATCH_MCP_ALLOWED_ORIGINS` | backend | local frontend origins | Comma-separated browser Origin allowlist for MCP |

`POST /api/jobs/discover` is also rate limited to 5 calls per client per 10 minutes (HTTP 429). Put a reverse proxy in front if you expose the API publicly, and set both token variables.

### Application documents

On a job page, upload a resume and explicitly consent before generation. The request
sends the reviewed CV text and public job posting to Google Gemini API. An existing
resume profile is loaded automatically; the extracted text can be corrected before
generation. The resume page also lets users edit parsed skills, titles, experience,
education, and source text. Choosing another file for one-time generation does not
replace the saved profile or persist a second copy. Install Tectonic (recommended) or a
TeX distribution on the backend host; Tectonic may need outbound network access to fetch
TeX resources on its first compile. Generation returns an explicit error if no compiler
is available. The generated structure is single-column and text-based, but no ATS
compatibility or hiring outcome is guaranteed; review all claims before use. Scanned PDFs
need OCR before their text can be extracted reliably.

To enable Gemini locally, set `GEMINI_API_KEY` in the backend process environment before
starting the API (PowerShell: `$env:GEMINI_API_KEY = 'YOUR_ROTATED_KEY'`). Keep it
server-side; never put it in a `NEXT_PUBLIC_*` variable or commit it to the repository.
If Gemini returns HTTP 429, check the selected model's quota and billing for that API key
in Google AI Studio before retrying.

### Remote MCP

The backend serves a Streamable HTTP MCP endpoint at `/mcp`. It provides read-only
`search_jobs`, `get_job`, and `list_job_sources` tools. These tools expose public job
listing data only; they do not expose resume profiles, application tracking, discovery,
or document generation. The endpoint is intentionally unauthenticated because its
tools expose only public listing data; requests are rate limited. The MCP SDK blocks
unlisted hosts and origins, so configure `DOTMATCH_MCP_ALLOWED_HOSTS` for the backend's
public host when deploying. Do not expose personal tools until user authentication
and per-user storage are implemented.

### Concurrency

The store is in-process memory persisted to a JSON snapshot: every read and write takes a lock, and saves go through a temp file plus an atomic `os.replace`, so a crash or a concurrent reader can never see a half-written file. Run a **single** uvicorn worker (the Makefile and Procfile both do) — `--workers N` would give each process its own copy of the store.

