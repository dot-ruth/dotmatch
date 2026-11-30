import html
import re

import httpx

from adapters.common import fetch_text, is_tech_job

OPPORTUNITIES_URL = "https://terac.com/opportunities"

CARD_RE = re.compile(r'<a[^>]+href="(/opportunities/[^"]+)"[^>]*>(.*?)</a>', re.DOTALL)
TITLE_RE = re.compile(r'<div class="[^"]*font-semibold[^"]*"[^>]*>(.*?)</div>', re.DOTALL)
DESC_RE = re.compile(r'<div class="[^"]*line-clamp-2[^"]*"[^>]*>(.*?)</div>', re.DOTALL)
PAY_RE = re.compile(r"<strong[^>]*>(.*?)</strong>", re.DOTALL)


def _clean(value: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", " ", value)).strip()


async def fetch_terac() -> list[dict]:
    """Fetch paid AI research opportunities from Terac's public board."""
    jobs = []
    seen: set[str] = set()

    async with httpx.AsyncClient(timeout=30) as client:
        try:
            page = await fetch_text(client, OPPORTUNITIES_URL)
            for path, card in CARD_RE.findall(page or ""):
                title_match = TITLE_RE.search(card)
                if not title_match or path in seen:
                    continue

                title = _clean(title_match.group(1))
                if not title:
                    continue

                desc_match = DESC_RE.search(card)
                pay_match = PAY_RE.search(card)
                description = _clean(desc_match.group(1)) if desc_match else ""
                if not is_tech_job(title):
                    continue
                pay = _clean(pay_match.group(1)) if pay_match else ""
                if pay:
                    description = f"{description}\n\nPay: {pay}".strip()

                seen.add(path)
                jobs.append(
                    {
                        "title": title,
                        "company": {"name": "Terac"},
                        "location": "Remote",
                        "remote": True,
                        "salary_min": None,
                        "salary_max": None,
                        "url": f"https://terac.com{path}",
                        "description": description,
                        "skills": [],
                        "experience_level": None,
                        "employment_type": "Contract",
                        "source_type": "terac",
                        "posted_at": None,
                    }
                )
        except Exception:
            pass

    return jobs
