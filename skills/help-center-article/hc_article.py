#!/usr/bin/env python3
"""help-center-article skill: CRUD for Butler Button Zoho Desk KB articles.

Subcommands:
  list                        List recent articles.
  tree                        Print category tree (shows which leaves host articles).
  create                      Create an article.
  update <id>                 Update an article.
  trash <id> [<id>...]        Move articles to trash.

Run with -h on any subcommand for flag details.
"""
import argparse, asyncio, json, sys, tempfile, shutil, pathlib
from playwright.async_api import async_playwright

try:
    from pycookiecheat import chrome_cookies
except ImportError:
    print("pip install pycookiecheat", file=sys.stderr); sys.exit(1)

BASE = "https://help.veltmtours.com"
ORG = "60044862094"
DEPT_SLUG = "veltm-tours-private-limited"
AGENT_URL = f"{BASE}/agent/butlerbutton/{DEPT_SLUG}/knowledge-base"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
ROOT_CAT = "213924000000284017"


def _cookies():
    raw = chrome_cookies(BASE)
    return [{"name": n, "value": str(v), "domain": dom, "path": "/",
             "secure": True, "httpOnly": False, "sameSite": "None"}
            for n, v in raw.items()
            for dom in [".zoho.com", "help.veltmtours.com"]]


class Client:
    def __init__(self):
        self._csrf = ""
        self._ctx = None
        self._page = None
        self._tmp = None

    async def __aenter__(self):
        self._tmp = tempfile.mkdtemp(prefix="hc_skill_")
        self._pw = await async_playwright().start()
        self._ctx = await self._pw.chromium.launch_persistent_context(
            self._tmp, executable_path=CHROME, headless=False,
            args=["--no-first-run", "--no-default-browser-check"])
        self._page = self._ctx.pages[0] if self._ctx.pages else await self._ctx.new_page()

        def on_req(req):
            h = req.headers.get("x-zcsrf-token", "")
            if h and "crmcsrfparam" in h and not self._csrf:
                self._csrf = h
        self._ctx.on("request", on_req)
        await self._ctx.add_cookies(_cookies())
        await self._page.goto(AGENT_URL, wait_until="domcontentloaded")
        await self._page.wait_for_timeout(8000)
        if not self._csrf:
            raise RuntimeError("Failed to capture CSRF token. Log into Zoho Desk in Chrome first.")
        return self

    async def __aexit__(self, *exc):
        await self._ctx.close()
        await self._pw.stop()
        shutil.rmtree(self._tmp, ignore_errors=True)

    async def _fetch(self, method, path, body=None):
        return await self._page.evaluate(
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
            [self._csrf, method, path, body])

    async def list_articles(self, limit=20):
        r = await self._fetch("GET", f"/zd/butlerbutton/api/v1/articles?orgId={ORG}&limit={limit}")
        return r["parsed"]["data"]

    async def tree(self):
        r = await self._fetch("GET", f"/zd/butlerbutton/api/v1/kbRootCategories/{ROOT_CAT}/categoryTree?orgId={ORG}")
        return r["parsed"]

    async def create(self, payload):
        r = await self._fetch("POST", f"/zd/butlerbutton/api/v1/articles?orgId={ORG}", payload)
        if r["status"] not in (200, 201):
            raise RuntimeError(f"create failed {r['status']}: {r['text'][:400]}")
        return r["parsed"]

    async def update(self, aid, payload):
        r = await self._fetch("PATCH", f"/zd/butlerbutton/api/v1/articles/{aid}?orgId={ORG}", payload)
        if r["status"] != 200:
            raise RuntimeError(f"update failed {r['status']}: {r['text'][:400]}")
        return r["parsed"]

    async def trash(self, ids):
        r = await self._fetch("POST", f"/zd/butlerbutton/api/v1/articles/moveToTrash?orgId={ORG}", {"ids": ids})
        if r["status"] != 200:
            raise RuntimeError(f"trash failed {r['status']}: {r['text'][:400]}")
        return r["parsed"]


def _read_answer(args):
    if args.answer_file:
        return pathlib.Path(args.answer_file).read_text()
    return args.answer or ""


async def main():
    p = argparse.ArgumentParser()
    sp = p.add_subparsers(dest="cmd", required=True)

    sp.add_parser("list").add_argument("--limit", type=int, default=20)
    sp.add_parser("tree")

    for name in ("create",):
        s = sp.add_parser(name)
        s.add_argument("--title", required=True)
        s.add_argument("--answer")
        s.add_argument("--answer-file")
        s.add_argument("--category", required=True, help="categoryId (LEAF, not container)")
        s.add_argument("--status", default="Draft", choices=["Draft", "Published", "Review"])
        s.add_argument("--permission", default="AGENTS", choices=["ALL", "REGISTEREDUSERS", "AGENTS"])
        s.add_argument("--locale", default="en")

    u = sp.add_parser("update")
    u.add_argument("id")
    u.add_argument("--title")
    u.add_argument("--answer")
    u.add_argument("--answer-file")
    u.add_argument("--status", choices=["Draft", "Published", "Review"])
    u.add_argument("--permission", choices=["ALL", "REGISTEREDUSERS", "AGENTS"])

    t = sp.add_parser("trash")
    t.add_argument("ids", nargs="+")

    args = p.parse_args()

    async with Client() as c:
        if args.cmd == "list":
            arts = await c.list_articles(args.limit)
            for a in arts:
                print(f"{a['id']}  [{a['status']:9}] {a.get('permission',''):15} cat={a['categoryId']}  {a['title'][:70]}")
        elif args.cmd == "tree":
            print(json.dumps(await c.tree(), indent=2))
        elif args.cmd == "create":
            answer = _read_answer(args)
            if not answer:
                sys.exit("Provide --answer or --answer-file")
            body = {"title": args.title, "answer": answer, "categoryId": args.category,
                    "status": args.status, "permission": args.permission, "locale": args.locale}
            r = await c.create(body)
            print(f"CREATED id={r['id']}  title={r['title']}  status={r['status']}")
        elif args.cmd == "update":
            body = {}
            if args.title: body["title"] = args.title
            ans = _read_answer(args)
            if ans: body["answer"] = ans
            if args.status: body["status"] = args.status
            if args.permission: body["permission"] = args.permission
            if not body: sys.exit("No update fields given")
            r = await c.update(args.id, body)
            print(f"UPDATED id={r['id']}  title={r['title']}  status={r['status']}")
        elif args.cmd == "trash":
            r = await c.trash(args.ids)
            for x in r["results"]:
                print(f"{'OK' if x['success'] else 'FAIL'}  {x['id']}  {x.get('errors')}")


if __name__ == "__main__":
    asyncio.run(main())
