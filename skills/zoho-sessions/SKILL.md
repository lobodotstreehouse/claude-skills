# zoho-sessions

Per-product authenticated session adapters for Zoho products. **Each adapter owns the quirks of ONE Zoho surface.** There is no unified `ZohoSession` — verified empirically 2026-04-23 that Desk, Sites, and CRM each use different auth/CSRF schemes.

## Adapters

| Product | Class | Auth | Status |
|---|---|---|---|
| Desk | `DeskSession` | Cookies + `x-zcsrf-token: crmcsrfparam=...` via `fetch` | READY |
| Sites | `SitesSession` | Cookies + `$X.post` from editor tab | READY |
| CRM | `CRMSession` | OAuth Bearer (self-client) | NOT IMPLEMENTED — use butler-button-skills MCP |
| Cliq | — | — | Use butler-button-skills MCP (`send_cliq_*`) |
| Mail | — | — | Use butler-button-skills MCP (`send_email`) |

## Install

```bash
pip install playwright pycookiecheat
python3 -m playwright install chromium
```

## Gotchas we already handle

- **Chrome must already be logged into the target Zoho product.** `pycookiecheat` reads from Chrome's cookie store; no cookies = no auth.
- **Cookies must be duplicated across `.zoho.com` AND the product subdomain.** Either alone fails.
- **Playwright must run headful (`headless=False`).** Zoho's SPA loader detects headless and stalls.
- **Settle wait of 8s (Desk) / 3s after `$X` ready (Sites)** is needed before the session is usable.
- **Desk:** `x-zcsrf-token` must contain the substring `crmcsrfparam`. Other `x-zcsrf-token` headers exist on the page and are not valid.
- **Sites:** `fetch` with `x-zcsrf-token` returns `INVALID_CSRF_TOKEN`. MUST use `window.$X.post` from a page.evaluate. Implementation uses a fire-and-store poll pattern (no async/await in the injected JS because it runs across page contexts that can be destroyed).

## Examples

### Desk — list articles
```python
import asyncio
from zoho_sessions import DeskSession

ORG = "60044862094"

async def main():
    async with DeskSession(
        portal_base="https://help.veltmtours.com",
        agent_warmup="https://help.veltmtours.com/agent/butlerbutton/veltm-tours-private-limited/knowledge-base",
    ) as s:
        r = await s.fetch("GET", f"/zd/butlerbutton/api/v1/articles?orgId={ORG}&limit=5")
        for a in r["parsed"]["data"]:
            print(a["id"], a["title"])

asyncio.run(main())
```

### Sites — bump inject version and publish
```python
import asyncio, re
from zoho_sessions import SitesSession

SITE_ID = "413198000000002010"
HOST = "sitebuilder-60059075182.zohositescontent.in"

async def main():
    async with SitesSession(site_id=SITE_ID, editor_host=HOST) as s:
        await s.open_editor("/settings/code/header")
        hfc = await s.x_request("GET", f"/zs-site/api/v1/sites/{SITE_ID}/headerfootercode")
        snippet = hfc["data"].get("snippet") or hfc["data"]
        header = snippet["headercode"]
        new_header = re.sub(r'(inject-[^"]+\.js\?v=)(\d+)',
                            lambda m: f"{m.group(1)}{int(m.group(2))+1}", header)
        await s.x_request("POST", f"/zs-site/api/v1/sites/{SITE_ID}/headerfootercode",
                          body={"snippet": {"headercode": new_header, "footercode": snippet.get("footercode","")}})
        print(await s.publish())

asyncio.run(main())
```

## Self-test

```bash
python3 selftest.py
```

Performs a Desk round-trip (GET /articles count) and a Sites handshake (verifies `$X` loads). Does NOT mutate any state.
