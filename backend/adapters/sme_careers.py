async def fetch_sme_careers() -> list[dict]:
    """SME Careers has no public listing feed.

    Its dashboard and ``api.sme.careers/v1/jobs`` endpoint both require an
    authenticated candidate session, so discovery skips it until a public feed
    exists. The source stays listed on the dashboard for that reason.
    """
    return []
