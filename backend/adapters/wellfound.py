import html
import re

import httpx

from adapters.common import fetch_text, is_dev_job, parse_rfc2822_date

RSS_URL = "https://wellfound.com/rss/jobs"

ITEM_RE = re.compile(r"<item>(.*?)</item>", re.DOTALL)
TITLE_RE = re.compile(r"<title>(.*?)</title>", re.DOTALL)
LINK_RE = re.compile(r"<link>(.*?)</link>", re.DOTALL)
DESC_RE = re.compile(r"<description>(.*?)</description>", re.DOTALL)
DATE_RE = re.compile(r"<pubDate>(.*?)</pubDate>", re.DOTALL)


def _clean(value: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", " ", value)).strip()


async def fetch_wellfound() -> list[dict]:
    """Fetch software engineering jobs from WellFound's public RSS feed.

    WellFound sits behind Cloudflare, so this returns an empty list when the
    feed is blocked. The source stays wired for when a public feed is reachable.
    """
    jobs = []

    async with httpx.AsyncClient(timeout=30) as client:
        try:
            xml = await fetch_text(client, RSS_URL)
            for item in ITEM_RE.findall(xml or ""):
                title_match = TITLE_RE.search(item)
                link_match = LINK_RE.search(item)
                if not title_match or not link_match:
                    continue

                title = _clean(title_match.group(1))
                if not title or not is_dev_job(title):
                    continue

                desc_match = DESC_RE.search(item)
                date_match = DATE_RE.search(item)
                jobs.append(
                    {
                        "title": title,
                        "company": {"name": "Unknown"},
                        "location": "Remote",
                        "remote": True,
                        "salary_min": None,
                        "salary_max": None,
                        "url": link_match.group(1).strip(),
                        "description": _clean(desc_match.group(1)) if desc_match else "",
                        "skills": [],
                        "experience_level": None,
                        "employment_type": None,
                        "source_type": "wellfound",
                        "posted_at": parse_rfc2822_date(date_match.group(1) if date_match else None),
                    }
                )
        except Exception:
            pass

    return jobs
