#!/usr/bin/env python3
"""github-pages-inject-bump: commit+push a Zoho inject script, bump ?v=N in Zoho
Sites header code, publish the site, and verify the live URL serves the new
version.

Assumptions:
- Inject scripts live in a git repo checked out locally.
- The repo is pushed to GitHub Pages which serves the scripts.
- Zoho Sites header code contains <script> tags referencing those inject files
  with `?v=N` cache-bust query params.

Subcommands:
  publish <inject-file> [--message M] [--verify-url URL]
      Commits the modified inject file, pushes, bumps ?v= in Sites header code
      for all matching inject refs, saves, and publishes.

  verify <url>
      curls the URL and reports the ?v=N values it sees for inject-* scripts.
"""
import argparse, asyncio, json, os, re, subprocess, sys, time
from pathlib import Path
from urllib.request import urlopen

THIS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(THIS), "zoho-sessions"))
from zoho_sessions import SitesSession

DEFAULTS = {
    "site_id": "413198000000002010",
    "editor_host": "sitebuilder-60059075182.zohositescontent.in",
    "verify_url": "https://www.butlerbutton.co",
}


def sh(cmd, cwd=None, check=True):
    r = subprocess.run(cmd, cwd=cwd, shell=isinstance(cmd, str), capture_output=True, text=True)
    if check and r.returncode != 0:
        raise RuntimeError(f"cmd failed: {cmd}\nstderr: {r.stderr}")
    return r.stdout.strip()


def find_repo_root(p: Path) -> Path:
    p = p.resolve()
    while p != p.parent:
        if (p / ".git").exists(): return p
        p = p.parent
    raise RuntimeError(f"Not inside a git repo: {p}")


def git_commit_and_push(repo: Path, file_rel: str, message: str) -> str:
    status = sh(["git", "status", "--porcelain", file_rel], cwd=str(repo))
    if not status:
        print(f"[git] no changes to {file_rel}, skipping commit")
        return sh(["git", "rev-parse", "HEAD"], cwd=str(repo))
    sh(["git", "add", file_rel], cwd=str(repo))
    sh(["git", "commit", "-m", message], cwd=str(repo))
    sh(["git", "push"], cwd=str(repo))
    sha = sh(["git", "rev-parse", "HEAD"], cwd=str(repo))
    print(f"[git] pushed {sha[:8]} — {message}")
    return sha


async def bump_and_publish(site_id: str, editor_host: str, inject_basename: str):
    """Open Sites editor, read header code, bump ?v= for all inject-{basename}*.js refs,
    save and publish. Returns {old_v, new_v, save_ok, publish_ok}."""
    async with SitesSession(site_id=site_id, editor_host=editor_host) as s:
        await s.open_editor("/settings/code/header")
        # Read current header code via plain fetch GET (empirically works)
        r = await s.fetch_get(f"/zs-site/api/v1/sites/{site_id}/headerfootercode")
        if not r["ok"]:
            raise RuntimeError(f"fetch header failed: {r}")
        snippet = r["parsed"].get("snippet") or r["parsed"]
        header = snippet.get("headercode") or ""
        footer = snippet.get("footercode") or ""

        # Match inject-{basename}...js?v=N (basename without the .js)
        stem = inject_basename.replace(".js", "")
        pattern = re.compile(rf'({re.escape(stem)}[^"\'?]*\.js\?v=)(\d+)')
        matches = pattern.findall(header)
        if not matches:
            # Fall back to bumping ALL inject-*.js refs (matches 24-bump-and-publish.py behavior)
            pattern = re.compile(r'(inject-[^"\'?]*\.js\?v=)(\d+)')
            matches = pattern.findall(header)
            if not matches:
                raise RuntimeError("No ?v=N inject refs found in header code")

        old_v = max(int(v) for _, v in matches)
        new_v = old_v + 1
        new_header = pattern.sub(lambda m: f"{m.group(1)}{new_v}", header)
        if new_header == header:
            raise RuntimeError("Version bump substitution made no changes")

        save = await s.x_request("POST", f"/zs-site/api/v1/sites/{site_id}/headerfootercode",
                                 body={"snippet": {"headercode": new_header, "footercode": footer}})
        pub = await s.publish()
        return {"old_v": old_v, "new_v": new_v, "save": save, "publish": pub}


def verify_live(url: str, expected_v: int = None, timeout: int = 45) -> dict:
    """Poll URL until it serves a new ?v=N, or timeout."""
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        try:
            html = urlopen(url, timeout=15).read().decode("utf-8", errors="ignore")
            vs = [int(m) for m in re.findall(r'inject-[^"\']+\.js\?v=(\d+)', html)]
            last = {"http_ok": True, "vs": vs}
            if expected_v is None and vs:
                return last
            if expected_v is not None and any(v >= expected_v for v in vs):
                last["matched_expected"] = True
                return last
        except Exception as e:
            last = {"http_ok": False, "err": str(e)[:200]}
        time.sleep(5)
    return last or {"http_ok": False, "err": "timeout with no response"}


async def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("publish")
    p.add_argument("inject_file", help="Path to the modified inject-*.js file")
    p.add_argument("--message", default="update inject script")
    p.add_argument("--site-id", default=DEFAULTS["site_id"])
    p.add_argument("--editor-host", default=DEFAULTS["editor_host"])
    p.add_argument("--verify-url", default=DEFAULTS["verify_url"])
    p.add_argument("--skip-git", action="store_true")
    p.add_argument("--skip-verify", action="store_true")
    v = sp.add_parser("verify")
    v.add_argument("url", nargs="?", default=DEFAULTS["verify_url"])
    args = ap.parse_args()

    if args.cmd == "verify":
        r = verify_live(args.url, expected_v=None, timeout=15)
        print(json.dumps(r, indent=2))
        return

    # publish flow
    inject_path = Path(args.inject_file).resolve()
    if not inject_path.exists():
        sys.exit(f"not found: {inject_path}")
    basename = inject_path.name

    result = {"inject": basename}
    if not args.skip_git:
        repo = find_repo_root(inject_path)
        rel = str(inject_path.relative_to(repo))
        result["commit_sha"] = git_commit_and_push(repo, rel, args.message)

    bump = await bump_and_publish(args.site_id, args.editor_host, basename)
    result.update({
        "old_v": bump["old_v"], "new_v": bump["new_v"],
        "save_ok": bool(bump["save"].get("ok")),
        "publish_ok": bool(bump["publish"].get("ok")),
    })

    if not args.skip_verify:
        result["live_verified"] = verify_live(args.verify_url, expected_v=bump["new_v"], timeout=60)

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
