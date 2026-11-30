import html
import re

import httpx

from adapters.common import fetch_text, is_tech_job

BASE_URL = "https://yoailabs.careers-page.com"
MAX_PAGES = 5

CARD_RE = re.compile(r'<article class="mb-3 job-card">(.*?)</article>', re.DOTALL)
TITLE_RE = re.compile(r'data-job-title="([^"]*)"')
ID_RE = re.compile(r'data-job-id="([^"]*)"')
CITY_RE = re.compile(r'data-job-city="([^"]*)"')
COUNTRY_RE = re.compile(r'data-job-country="([^"]*)"')


async def fetch_yoailabs() -> list[dict]:
    """Fetch AI training jobs from YO AI Labs' careers page."""
    jobs = []
    seen: set[str] = set()

    async with httpx.AsyncClient(timeout=30) as client:
        for page in range(1, MAX_PAGES + 1):
            try:
                listing = await fetch_text(client, BASE_URL, params={"page": page})
                cards = CARD_RE.findall(listing or "")
                if not cards:
                    break

                for card in cards:
                    title_match = TITLE_RE.search(card)
                    id_match = ID_RE.search(card)
                    if not title_match or not id_match:
                        continue

                    title = html.unescape(title_match.group(1)).strip()
                    job_id = id_match.group(1)
                    if not title or job_id in seen or not is_tech_job(title):
                        continue

                    city_match = CITY_RE.search(card)
                    country_match = COUNTRY_RE.search(card)
                    city = html.unescape(city_match.group(1)) if city_match else ""
                    country = html.unescape(country_match.group(1)) if country_match else ""
                    location = ", ".join(part for part in (city, country) if part) or "Remote"

                    seen.add(job_id)
                    jobs.append(
                        {
                            "title": title,
                            "company": {"name": "YO AI Labs"},
                            "location": location,
                            "remote": "remote" in (f"{title} {location}").lower(),
                            "salary_min": None,
                            "salary_max": None,
                            "url": f"{BASE_URL}/jobs/{job_id}",
                            "description": "",
                            "skills": [],
                            "experience_level": None,
                            "employment_type": None,
                            "source_type": "yoailabs",
                            "posted_at": None,
                        }
                    )
            except Exception:
                break

    return jobs
