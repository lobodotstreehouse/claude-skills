#!/usr/bin/env python3
"""zoho-desk-kb: CRUD for Zoho Desk KB articles. Built on zoho-sessions.DeskSession.

Subcommands:
  list [--limit N]
  tree
  create --title T [--answer ... | --answer-file F] --category CAT [--status ...] [--permission ...]
  update ID [--title T] [--answer ... | --answer-file F] [--status ...] [--permission ...]
  trash ID [ID ...]

Portal/org defaults to Butler Button but can be overridden via flags or env vars.
"""
import argparse, asyncio, json, sys, os, pathlib

# Make sibling skill importable
THIS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(THIS), "zoho-sessions"))
from zoho_sessions import DeskSession

DEFAULTS = {
    "portal_base": "https://help.veltmtours.com",
    "portal_slug": "butlerbutton",           # used in /zd/{slug}/api/v1/... paths
    "dept_slug": "veltm-tours-private-limited",
    "org": "60044862094",
    "root_cat": "213924000000284017",
    "default_leaf_cat": "213924000001134001",
}


def cfg(args):
    return {
        "portal_base": args.portal_base or os.environ.get("ZOHO_DESK_BASE") or DEFAULTS["portal_base"],
        "portal_slug": args.portal_slug or os.environ.get("ZOHO_DESK_PORTAL") or DEFAULTS["portal_slug"],
        "dept_slug":   args.dept_slug   or os.environ.get("ZOHO_DESK_DEPT")   or DEFAULTS["dept_slug"],
        "org":         args.org         or os.environ.get("ZOHO_DESK_ORG")    or DEFAULTS["org"],
        "root_cat":    args.root_cat    or os.environ.get("ZOHO_DESK_ROOT_CAT") or DEFAULTS["root_cat"],
    }


def _api(c, path_suffix):
    # Helper to build /zd/{slug}/api/v1/... paths with orgId query param
    sep = "&" if "?" in path_suffix else "?"
    return f"/zd/{c['portal_slug']}/api/v1/{path_suffix.lstrip('/')}{sep}orgId={c['org']}"


async def do_list(session, c, limit):
    r = await session.fetch("GET", _api(c, f"articles") + f"&limit={limit}")
    return r["parsed"]["data"]


async def do_tree(session, c):
    r = await session.fetch("GET", _api(c, f"kbRootCategories/{c['root_cat']}/categoryTree"))
    return r["parsed"]


async def do_create(session, c, payload):
    r = await session.fetch("POST", _api(c, "articles"), payload)
    if r["status"] not in (200, 201):
        raise RuntimeError(f"create failed {r['status']}: {r['text'][:400]}")
    return r["parsed"]


async def do_update(session, c, aid, payload):
    r = await session.fetch("PATCH", _api(c, f"articles/{aid}"), payload)
    if r["status"] != 200:
        raise RuntimeError(f"update failed {r['status']}: {r['text'][:400]}")
    return r["parsed"]


async def do_trash(session, c, ids):
    r = await session.fetch("POST", _api(c, "articles/moveToTrash"), {"ids": ids})
    if r["status"] != 200:
        raise RuntimeError(f"trash failed {r['status']}: {r['text'][:400]}")
    return r["parsed"]


def read_answer(args):
    if getattr(args, "answer_file", None):
        return pathlib.Path(args.answer_file).read_text()
    return getattr(args, "answer", None) or ""


def add_common(p):
    p.add_argument("--portal-base")
    p.add_argument("--portal-slug")
    p.add_argument("--dept-slug")
    p.add_argument("--org")
    p.add_argument("--root-cat")


async def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)

    s = sp.add_parser("list");   s.add_argument("--limit", type=int, default=20); add_common(s)
    s = sp.add_parser("tree");   add_common(s)
    s = sp.add_parser("create")
    s.add_argument("--title", required=True)
    s.add_argument("--answer"); s.add_argument("--answer-file")
    s.add_argument("--category", required=True, help="LEAF categoryId (run `list` to find one)")
    s.add_argument("--status", default="Draft", choices=["Draft", "Published", "Review"])
    s.add_argument("--permission", default="AGENTS", choices=["ALL", "REGISTEREDUSERS", "AGENTS"])
    s.add_argument("--locale", default="en"); add_common(s)
    s = sp.add_parser("update")
    s.add_argument("id")
    s.add_argument("--title"); s.add_argument("--answer"); s.add_argument("--answer-file")
    s.add_argument("--status", choices=["Draft", "Published", "Review"])
    s.add_argument("--permission", choices=["ALL", "REGISTEREDUSERS", "AGENTS"]); add_common(s)
    s = sp.add_parser("trash");  s.add_argument("ids", nargs="+"); add_common(s)

    args = ap.parse_args()
    c = cfg(args)
    warmup = f"{c['portal_base']}/agent/{c['portal_slug']}/{c['dept_slug']}/knowledge-base"

    async with DeskSession(portal_base=c["portal_base"], agent_warmup=warmup) as sess:
        if args.cmd == "list":
            arts = await do_list(sess, c, args.limit)
            for a in arts:
                print(f"{a['id']}  [{a['status']:9}] {a.get('permission',''):15} cat={a['categoryId']}  {a['title'][:70]}")
        elif args.cmd == "tree":
            print(json.dumps(await do_tree(sess, c), indent=2))
        elif args.cmd == "create":
            ans = read_answer(args)
            if not ans: sys.exit("Provide --answer or --answer-file")
            body = {"title": args.title, "answer": ans, "categoryId": args.category,
                    "status": args.status, "permission": args.permission, "locale": args.locale}
            r = await do_create(sess, c, body)
            print(f"CREATED id={r['id']}  title={r['title']}  status={r['status']}")
        elif args.cmd == "update":
            body = {}
            if args.title: body["title"] = args.title
            ans = read_answer(args)
            if ans: body["answer"] = ans
            if args.status: body["status"] = args.status
            if args.permission: body["permission"] = args.permission
            if not body: sys.exit("No update fields given")
            r = await do_update(sess, c, args.id, body)
            print(f"UPDATED id={r['id']}  title={r['title']}  status={r['status']}")
        elif args.cmd == "trash":
            r = await do_trash(sess, c, args.ids)
            for x in r["results"]:
                print(f"{'OK' if x['success'] else 'FAIL'}  {x['id']}  {x.get('errors')}")


if __name__ == "__main__":
    asyncio.run(main())
