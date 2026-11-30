import httpx

from adapters.common import fetch_json, is_tech_job, parse_iso_date

API_URL = "https://www.adzzat.com/api/v1/public/jobs"
PAGE_SIZE = 100
MAX_PAGES = 3


async def fetch_adzzat() -> list[dict]:
    """Fetch AI training jobs from Adzzat's public jobs API."""
    jobs = []

    async with httpx.AsyncClient(timeout=30) as client:
        for page in range(MAX_PAGES):
            try:
                data = await fetch_json(
                    client,
                    "GET",
                    API_URL,
                    params={"limit": PAGE_SIZE, "offset": page * PAGE_SIZE},
                )
                items = (data or {}).get("jobs") or []
                if not items:
                    break

                for item in items:
                    title = (item.get("title") or "").strip()
                    if not title or not is_tech_job(title):
                        continue

                    location = item.get("location") or "Remote"
                    jobs.append(
                        {
                            "title": title,
                            "company": {"name": item.get("company") or "Adzzat"},
                            "location": location,
                            "remote": "remote" in location.lower(),
                            "salary_min": None,
                            "salary_max": None,
                            "url": item.get("sourceUrl") or f"https://www.adzzat.com/jobs/{item.get('id')}",
                            "description": item.get("description") or "",
                            "skills": item.get("skills") or [],
                            "experience_level": None,
                            "employment_type": item.get("jobType"),
                            "source_type": "adzzat",
                            "posted_at": parse_iso_date(item.get("createdAt")),
                        }
                    )
            except Exception:
                break

    return jobs
