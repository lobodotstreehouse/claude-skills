#!/usr/bin/env python3
"""Non-mutating self-test for zoho-sessions. Verifies Desk round-trip + Sites handshake."""
import asyncio, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from zoho_sessions import DeskSession, SitesSession

ORG = os.environ.get("ZOHO_DESK_ORG", "60044862094")
DESK_WARMUP = os.environ.get("ZOHO_DESK_WARMUP",
    "https://help.veltmtours.com/agent/butlerbutton/veltm-tours-private-limited/knowledge-base")
DESK_BASE = os.environ.get("ZOHO_DESK_BASE", "https://help.veltmtours.com")
DESK_LIST = os.environ.get("ZOHO_DESK_LIST_PATH", f"/zd/butlerbutton/api/v1/articles?orgId={ORG}&limit=1")

SITE_ID = os.environ.get("ZOHO_SITE_ID", "413198000000002010")
SITE_HOST = os.environ.get("ZOHO_SITE_HOST", "sitebuilder-60059075182.zohositescontent.in")


async def test_desk():
    print("[desk] opening session...")
    async with DeskSession(portal_base=DESK_BASE, agent_warmup=DESK_WARMUP) as s:
        print(f"[desk] CSRF captured: {bool(s.csrf)}")
        r = await s.fetch("GET", DESK_LIST)
        ok = r["status"] == 200 and "data" in (r.get("parsed") or {})
        print(f"[desk] GET {DESK_LIST} -> {r['status']}  ok={ok}")
        return ok


async def test_sites():
    print("[sites] opening session...")
    async with SitesSession(site_id=SITE_ID, editor_host=SITE_HOST) as s:
        has_x = await s.page.evaluate("typeof window.$X === 'object' && typeof window.app === 'object'")
        print(f"[sites] $X + app loaded: {has_x}")
        await s.open_editor("/settings/code/header")
        r = await s.fetch_get(f"/zs-site/api/v1/sites/{SITE_ID}/headerfootercode")
        ok = r.get("ok") and (r.get("parsed") or {}).get("snippet") is not None
        print(f"[sites] GET headerfootercode -> status={r.get('status')} ok={ok}")
        return has_x and ok


async def main():
    results = {}
    for name, coro in [("desk", test_desk()), ("sites", test_sites())]:
        try:
            results[name] = await coro
        except Exception as e:
            results[name] = False
            print(f"[{name}] FAIL: {type(e).__name__}: {e}")
    print("\n=== SELFTEST ===")
    for k, v in results.items():
        print(f"  {k}: {'PASS' if v else 'FAIL'}")
    sys.exit(0 if all(results.values()) else 1)


if __name__ == "__main__":
    asyncio.run(main())
