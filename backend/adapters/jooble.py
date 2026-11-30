import os

import httpx

from adapters.common import fetch_json, is_dev_job, parse_iso_date

API_URL = "https://jooble.org/api"
QUERIES = ("software engineer", "developer", "devops", "data engineer")


async def fetch_jooble() -> list[dict]:
    """Fetch software engineering jobs from Jooble's API.

    Jooble requires a free API key, supplied through ``JOOBLE_API_KEY``. Without
    a key the source is skipped so the rest of discovery still runs.
    """
    api_key = os.environ.get("JOOBLE_API_KEY", "").strip()
    if not api_key:
        return []

    jobs = []
    async with httpx.AsyncClient(timeout=30) as client:
        for keywords in QUERIES:
            try:
                data = await fetch_json(
                    client,
                    "POST",
                    f"{API_URL}/{api_key}",
                    json={"keywords": keywords, "location": ""},
                )
                for item in (data or {}).get("jobs", []):
                    title = (item.get("title") or "").strip()
                    if not title or not is_dev_job(title):
                        continue

                    location = item.get("location") or "Remote"
                    jobs.append(
                        {
                            "title": title,
                            "company": {"name": item.get("company") or "Unknown"},
                            "location": location,
                            "remote": "remote" in location.lower(),
                            "salary_min": None,
                            "salary_max": None,
                            "url": item.get("link", ""),
                            "description": item.get("snippet", ""),
                            "skills": [],
                            "experience_level": None,
                            "employment_type": item.get("type"),
                            "source_type": "jooble",
                            "posted_at": parse_iso_date(item.get("updated")),
                        }
                    )
            except Exception:
                continue

    return jobs
