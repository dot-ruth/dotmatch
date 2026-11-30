import httpx

from adapters.common import fetch_json, is_dev_job, parse_unix_timestamp

FEEDS = (
    (
        "https://raw.githubusercontent.com/SimplifyJobs/New-Grad-Positions/dev/.github/scripts/listings.json",
        "Full-time",
    ),
    (
        "https://raw.githubusercontent.com/SimplifyJobs/Summer2026-Internships/dev/.github/scripts/listings.json",
        "Internship",
    ),
)
MAX_PER_FEED = 100


async def fetch_swelist() -> list[dict]:
    """Fetch new-grad and internship listings mirrored by SWE List."""
    jobs = []

    async with httpx.AsyncClient(timeout=60) as client:
        for feed_url, employment_type in FEEDS:
            try:
                data = await fetch_json(client, "GET", feed_url)
                if not isinstance(data, list):
                    continue

                count = 0
                for item in data:
                    if count >= MAX_PER_FEED:
                        break
                    if not item.get("active") or not item.get("is_visible"):
                        continue

                    title = (item.get("title") or "").strip()
                    if not title or not is_dev_job(title):
                        continue

                    locations = item.get("locations") or []
                    location = locations[0] if locations else "Remote"
                    category = item.get("category")
                    jobs.append(
                        {
                            "title": title,
                            "company": {"name": item.get("company_name") or "Unknown"},
                            "location": location,
                            "remote": "remote" in location.lower(),
                            "salary_min": None,
                            "salary_max": None,
                            "url": item.get("url", ""),
                            "description": "",
                            "skills": [category] if category else [],
                            "experience_level": None,
                            "employment_type": employment_type,
                            "source_type": "swelist",
                            "posted_at": parse_unix_timestamp(item.get("date_posted")),
                        }
                    )
                    count += 1
            except Exception:
                continue

    return jobs
