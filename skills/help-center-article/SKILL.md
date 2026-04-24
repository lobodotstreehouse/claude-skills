# help-center-article (DEPRECATED)

> **Superseded by [`zoho-desk-kb`](../zoho-desk-kb/).** The new skill generalizes across any Desk portal and is built on the shared `zoho-sessions` library. This folder is preserved only so existing references keep working.

Create, update, or trash articles in the Butler Button Zoho Desk Knowledge Base (portal `butlerbutton`, department `veltm-tours-private-limited`) without touching the Zoho UI.

## When to use
- Publishing a new KB article from Markdown or HTML source.
- Updating an existing article's title, body, status, or permission.
- Moving one or more articles to trash.

## Preconditions
- macOS with Google Chrome that has an active Zoho Desk agent session for `help.veltmtours.com` (log in once in Chrome, keep the profile).
- Python 3.9+ with `playwright` (v1.59.1 installed on this machine) and `pycookiecheat`.
- Chromium for Playwright already installed.

## Usage

```bash
python3 hc_article.py create --title "My title" --answer-file body.html \
    --category 213924000001134001 --status Draft --permission AGENTS

python3 hc_article.py update 213924000001155016 --title "New title" \
    --answer-file body.html --status Published

python3 hc_article.py trash 213924000001155016 213924000001155017

python3 hc_article.py list --limit 20
python3 hc_article.py tree
```

Flags:
- `--permission` one of `ALL` (public), `REGISTEREDUSERS`, `AGENTS` (internal, default)
- `--status` one of `Draft`, `Published`, `Review`
- `--locale` default `en`
- `--answer` inline HTML, or `--answer-file path` to read HTML from disk

## Known gotchas (do NOT relearn these)
- `categoryId` must be a LEAF category that already hosts articles. Using a root or container category returns a misleading 500. Run `hc_article.py list` to see which `categoryId` real articles use, or `hc_article.py tree` for the full tree.
- Body field is `answer` (HTML), not `content` or `body`.
- Required on create: `title`, `answer`, `categoryId`, `status`, `locale`.
- Do NOT send `rootCategoryId` or `helpCenterId`; server derives them.
- Delete uses `POST /articles/moveToTrash` with `{"ids":[...]}`, NOT `DELETE /articles/{id}` (returns 405).
- Playwright must run headless=False so Zoho's agent SPA can execute the session warmup that yields the CSRF token.

## How it works
1. Extracts Zoho cookies from Chrome via `pycookiecheat`.
2. Opens an agent-session Chromium window via Playwright, navigates to the KB agent page, and captures the `x-zcsrf-token` header from an outgoing request.
3. Makes all API calls via `page.evaluate(fetch(...))` so cookies and CSRF are shared with the page origin.

See `project_helphub_api_facts.md` in the memory bank for the full confirmed/disproven log.
