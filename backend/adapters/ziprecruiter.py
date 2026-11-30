import html
import re

import httpx

from adapters.common import fetch_text, is_dev_job, parse_rfc2822_date

RSS_URL = "https://www.ziprecruiter.co.uk/jobs.rss"
QUERIES = ("software engineer", "developer", "devops", "data engineer", "frontend", "backend")

ITEM_RE = re.compile(r"<item>(.*?)</item>", re.DOTALL)
TITLE_RE = re.compile(r"<title>(.*?)</title>", re.DOTALL)
LINK_RE = re.compile(r"<link>(.*?)</link>", re.DOTALL)
DESC_RE = re.compile(r"<description>(.*?)</description>", re.DOTALL)
DATE_RE = re.compile(r"<pubDate>(.*?)</pubDate>", re.DOTALL)
TITLE_PARTS_RE = re.compile(r"^(.*)\s+at\s+(.+?)\s+\(([^()]*)\)\s*$")


def _clean(value: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", " ", value)).strip()


async def fetch_ziprecruiter() -> list[dict]:
    """Fetch software engineering jobs from ZipRecruiter UK's RSS feeds."""
    jobs = []
    seen: set[str] = set()

    async with httpx.AsyncClient(timeout=30) as client:
        for query in QUERIES:
            try:
                xml = await fetch_text(client, RSS_URL, params={"q": query})
                for item in ITEM_RE.findall(xml or ""):
                    title_match = TITLE_RE.search(item)
                    link_match = LINK_RE.search(item)
                    if not title_match or not link_match:
                        continue

                    raw_title = _clean(title_match.group(1))
                    url = link_match.group(1).strip()
                    if not raw_title or not url or url in seen:
                        continue

                    parts = TITLE_PARTS_RE.match(raw_title)
                    if parts:
                        title, company, location = parts.groups()
                    else:
                        title, company, location = raw_title, "Unknown", "Remote"
                    title = title.strip()
                    if not is_dev_job(title):
                        continue

                    desc_match = DESC_RE.search(item)
                    date_match = DATE_RE.search(item)
                    seen.add(url)
                    jobs.append(
                        {
                            "title": title,
                            "company": {"name": company.strip() or "Unknown"},
                            "location": location.strip() or "Remote",
                            "remote": "remote" in (f"{title} {location}").lower(),
                            "salary_min": None,
                            "salary_max": None,
                            "url": url,
                            "description": _clean(desc_match.group(1)) if desc_match else "",
                            "skills": [],
                            "experience_level": None,
                            "employment_type": None,
                            "source_type": "ziprecruiter",
                            "posted_at": parse_rfc2822_date(date_match.group(1) if date_match else None),
                        }
                    )
            except Exception:
                continue

    return jobs
