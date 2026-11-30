import html
import re

import httpx

from adapters.common import fetch_text, is_dev_job

SEARCH_URL = "https://www.talentmate.com/jobs"
QUERIES = ("software", "developer", "engineer", "devops", "data")

ROW_RE = re.compile(r'<div class="job-details">(.*?)(?=<div class="job-details">|</tbody>)', re.DOTALL)
LINK_RE = re.compile(
    r'<a href="(https://www\.talentmate\.com/jobs/[^"]+)"[^>]*>\s*<h3[^>]*>(.*?)</h3>',
    re.DOTALL,
)
COMPANY_RE = re.compile(r'<span class="tm-building"></span>\s*<span>(.*?)</span>', re.DOTALL)
LOCATION_RE = re.compile(r'<span class="tm-location"></span>\s*<span>(.*?)</span>', re.DOTALL)
DESC_RE = re.compile(r'<div class="description">\s*<p>(.*?)</p>', re.DOTALL)


def _clean(value: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", " ", value)).strip()


async def fetch_talentmate() -> list[dict]:
    """Fetch software engineering jobs from Talentmate's UAE job search."""
    jobs = []
    seen: set[str] = set()

    async with httpx.AsyncClient(timeout=30) as client:
        for query in QUERIES:
            try:
                page = await fetch_text(client, SEARCH_URL, params={"job_title": query})
                for block in ROW_RE.findall(page or ""):
                    link_match = LINK_RE.search(block)
                    if not link_match:
                        continue

                    url, raw_title = link_match.groups()
                    title = _clean(raw_title)
                    if not title or not is_dev_job(title) or url in seen:
                        continue

                    company_match = COMPANY_RE.search(block)
                    location_match = LOCATION_RE.search(block)
                    desc_match = DESC_RE.search(block)

                    company = _clean(company_match.group(1)) if company_match else "Talentmate"
                    location = _clean(location_match.group(1)) if location_match else "UAE"
                    description = _clean(desc_match.group(1)) if desc_match else ""

                    seen.add(url)
                    jobs.append(
                        {
                            "title": title,
                            "company": {"name": company or "Talentmate"},
                            "location": location or "UAE",
                            "remote": "remote" in f"{title} {location}".lower(),
                            "salary_min": None,
                            "salary_max": None,
                            "url": url,
                            "description": description,
                            "skills": [],
                            "experience_level": None,
                            "employment_type": None,
                            "source_type": "talentmate",
                            "posted_at": None,
                        }
                    )
            except Exception:
                continue

    return jobs
