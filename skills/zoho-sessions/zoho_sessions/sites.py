"""Zoho Sites adapter. Auth = Chrome cookies + `$X.post` from editor tab.

DO NOT try fetch() with x-zcsrf-token here. That path returns INVALID_CSRF_TOKEN
(verified 2026-04-23). Sites SPA requires its internal `window.$X` XHR wrapper,
called from a page that has loaded the editor JS bundle.
"""
import json
from ._base import _PlaywrightContext


class SitesSession(_PlaywrightContext):
    """Authenticated session for Zoho Sites editor APIs.

    Usage:
        async with SitesSession(
            site_id="413198000000002010",
            editor_host="sitebuilder-60059075182.zohositescontent.in",
        ) as s:
            hfc = await s.x_request("GET", f"/zs-site/api/v1/sites/{site_id}/headerfootercode")
            await s.x_request("POST", f"/zs-site/api/v1/sites/{site_id}/headerfootercode",
                              body={"snippet": {"headercode": "...", "footercode": ""}})
            await s.x_request("POST", "/zs-site/api/v1/publish", body={})
    """

    def __init__(self, site_id: str, editor_host: str, settle_ms: int = 5000):
        editor_base = f"https://{editor_host}"
        warmup = f"{editor_base}/zcms/{site_id}/pages"
        super().__init__(
            cookie_url=editor_base,
            cookie_domains=[".zoho.com", f".{editor_host.split('.',1)[1]}", editor_host],
            warmup_url=warmup,
            settle_ms=settle_ms)
        self.site_id = site_id

    async def __aenter__(self):
        await super().__aenter__()
        # Wait for Zoho SPA to initialize $X and app globals
        await self.page.wait_for_function(
            "typeof window.$X==='object' && typeof window.app==='object'",
            timeout=30000)
        await self.page.wait_for_timeout(3000)
        return self

    async def open_editor(self, editor_path: str, settle_ms: int = 4000):
        """Navigate to a specific editor view (e.g. /settings/code/header)."""
        url = f"https://{self.cookie_url.split('://',1)[1].rstrip('/')}/zcms/{self.site_id}{editor_path}"
        try:
            await self.page.goto(url, wait_until="domcontentloaded", timeout=45000)
        except Exception as e:
            if "ERR_ABORTED" not in str(e):
                raise
        await self.page.wait_for_function(
            "typeof window.$X==='object' && typeof window.app==='object'", timeout=30000)
        await self.page.wait_for_timeout(settle_ms)

    async def x_request(self, method: str, path: str, body=None, timeout_ms: int = 15000):
        """WRITE-path only: use `$X.post/put/del` for POST/PUT/DELETE.

        Reads (GET) should use `fetch_get` instead — empirically `$X.get`'s success
        callback does not fire reliably from persistent-context Playwright, while
        plain fetch+cookies returns 200. Writes MUST go through $X because
        plain fetch POSTs return `INVALID_TICKET` (the Sites CSRF token is
        injected by $X internally).
        """
        method = method.upper()
        body_json = json.dumps(body if body is not None else {})
        xmethod_map = {"POST": "post", "PUT": "put", "DELETE": "del"}
        if method not in xmethod_map:
            raise ValueError(f"x_request is for writes. Use fetch_get for reads. Got: {method}")
        xmethod = xmethod_map[method]

        await self.page.evaluate(f"""() => {{
            window.__xres = undefined;
            window.__xdone = false;
            window.$X.{xmethod}({{
                url: {json.dumps(path)},
                headers: window.app.getHeaders(),
                bodyJSON: {body_json},
                success: function(r) {{ window.__xres = {{ok:true, data:r}}; window.__xdone = true; }},
                error: function(e) {{
                    let payload = null;
                    try {{ payload = (e && e.responseText) || (e && e.xhr && e.xhr.responseText) || JSON.stringify(e); }} catch(_) {{ payload = String(e); }}
                    window.__xres = {{ok:false, err: payload, status: (e && e.xhr && e.xhr.status) || null}};
                    window.__xdone = true;
                }},
            }});
        }}""")
        elapsed, step = 0, 250
        while elapsed < timeout_ms:
            if await self.page.evaluate("window.__xdone || false"):
                break
            await self.page.wait_for_timeout(step)
            elapsed += step
        return await self.page.evaluate("window.__xres || {ok:false, err:'timeout'}")

    async def fetch_get(self, path: str):
        """READ-path: plain fetch with credentials + standard Sites headers."""
        return await self.page.evaluate(
            """async ([path]) => {
                const r = await fetch(path, {
                    credentials: 'include',
                    headers: window.app.getHeaders(),
                });
                const txt = await r.text();
                let parsed = null; try { parsed = JSON.parse(txt); } catch(e) {}
                return {status: r.status, text: txt, parsed, ok: r.status>=200 && r.status<300};
            }""",
            [path])

    async def publish(self):
        """Convenience: POST /zs-site/api/v1/publish with empty body."""
        return await self.x_request("POST", "/zs-site/api/v1/publish", body={})
