"""Zoho Desk adapter. Auth = Chrome cookies + `x-zcsrf-token: crmcsrfparam=...`.

Empirically verified 2026-04-23 against help.veltmtours.com (butlerbutton portal).
"""
import json
from ._base import _PlaywrightContext


class DeskSession(_PlaywrightContext):
    """Authenticated session for Zoho Desk agent APIs.

    Usage:
        async with DeskSession(
            portal_base="https://help.veltmtours.com",
            agent_warmup="https://help.veltmtours.com/agent/butlerbutton/veltm-tours-private-limited/knowledge-base",
        ) as s:
            r = await s.fetch("GET", f"/zd/butlerbutton/api/v1/articles?orgId={ORG}")
    """

    def __init__(self, portal_base: str, agent_warmup: str, extra_cookie_domains=None):
        # Desk cookies live on both .zoho.com and the portal subdomain
        from urllib.parse import urlparse
        host = urlparse(portal_base).netloc
        domains = [".zoho.com", host] + (extra_cookie_domains or [])
        super().__init__(cookie_url=portal_base, cookie_domains=domains,
                         warmup_url=agent_warmup)
        self.csrf = ""

    def _attach_hooks(self):
        def on_req(req):
            h = req.headers.get("x-zcsrf-token", "")
            if h and "crmcsrfparam" in h and not self.csrf:
                self.csrf = h
        self._ctx.on("request", on_req)

    async def __aenter__(self):
        await super().__aenter__()
        if not self.csrf:
            raise RuntimeError(
                "Desk CSRF token not captured. Likely causes: "
                "(1) not logged in to Zoho Desk in Chrome, "
                "(2) warmup URL is not an agent-session page, "
                "(3) 8s settle was too short. Increase settle_ms.")
        return self

    async def fetch(self, method: str, path: str, body=None):
        """Make an authenticated API call. Returns {status, text, parsed}."""
        return await self.page.evaluate(
            """async ([csrf, method, path, body]) => {
                const opt = {method, headers: {'x-zcsrf-token': csrf}, credentials: 'include'};
                if (body !== null) {
                    opt.headers['Content-Type'] = 'application/json';
                    opt.body = JSON.stringify(body);
                }
                const r = await fetch(path, opt);
                const txt = await r.text();
                let parsed = null; try { parsed = JSON.parse(txt); } catch(e) {}
                return {status: r.status, text: txt, parsed};
            }""",
            [self.csrf, method, path, body])
