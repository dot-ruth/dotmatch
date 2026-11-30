import re

import httpx

from adapters.common import fetch_json, is_dev_job, parse_iso_date

SEARCH_URL = "https://cord.com/api/v2/public/search"
MAX_PAGES = 5


def _slug(value: str) -> str:
    """Turn a company or job title into a URL-safe slug."""
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def _salary(value):
    try:
        return int(float(value)) if value is not None else None
    except (TypeError, ValueError):
        return None


async def fetch_cord() -> list[dict]:
    """Fetch software engineering jobs from cord.com's public search API."""
    jobs = []

    async with httpx.AsyncClient(timeout=30) as client:
        for page in range(MAX_PAGES):
            try:
                data = await fetch_json(client, "GET", SEARCH_URL, params={"page": page})
                values = ((data or {}).get("data") or {}).get("values") or []
                if not values:
                    break

                for item in values:
                    title = (item.get("position") or "").strip()
                    if not title or not is_dev_job(title):
                        continue

                    company = (item.get("companyName") or "Unknown").strip()
                    remote_modes = [str(mode).lower() for mode in (item.get("remote") or [])]
                    seniorities = item.get("seniorities") or []
                    salary_visible = bool(item.get("salaryVisible"))

                    jobs.append(
                        {
                            "title": title,
                            "company": {"name": company},
                            "location": item.get("locationCity") or "Remote",
                            "remote": "remote" in remote_modes,
                            "salary_min": _salary(item.get("salaryMin")) if salary_visible else None,
                            "salary_max": _salary(item.get("salaryMax")) if salary_visible else None,
                            "url": (f"https://cord.com/u/{_slug(company)}/jobs/{item.get('listingID')}-{_slug(title)}"),
                            "description": "",
                            "skills": item.get("primarySkills") or [],
                            "experience_level": seniorities[0] if seniorities else None,
                            "employment_type": item.get("jobType"),
                            "source_type": "cord",
                            "posted_at": parse_iso_date(item.get("datePosted")),
                        }
                    )
            except Exception:
                break

    return jobs
