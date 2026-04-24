# zoho-desk-kb

Programmatic CRUD for Zoho Desk KB articles. Built on `zoho-sessions.DeskSession`. Generalized from the original `help-center-article` skill with explicit `--portal-slug`, `--dept-slug`, and `--org` flags so it works for any Desk portal, not just Butler Button.

## Usage

```bash
# Defaults target Butler Button (butlerbutton portal, veltm-tours-private-limited dept).
python3 hc_article.py list
python3 hc_article.py tree
python3 hc_article.py create --title "T" --answer-file body.html \
    --category 213924000001134001 --permission AGENTS --status Draft
python3 hc_article.py update <id> --title "T2" --status Published
python3 hc_article.py trash <id1> <id2>

# Other portal:
python3 hc_article.py list --portal-base https://help.example.com \
    --portal-slug example --dept-slug example-dept --org 12345
```

## Required on create
`title`, `answer` (HTML body), `categoryId` (LEAF), `status`, `locale`. `permission` defaults to `AGENTS` (internal).

## Disproven gotchas this skill encodes
- `rootCategoryId` is rejected as extra param on POST (422). Server derives it.
- `helpCenterId` query param is rejected (422). Scope is session-implicit.
- Non-leaf `categoryId` returns misleading 500, not 422. Use `list` to find working leaf IDs.
- `DELETE /articles/{id}` returns 405. Use `POST /articles/moveToTrash` with `{"ids":[...]}`.
- `content` / `body` are rejected; the body field is `answer`.
- Cookie-only fetch from a non-agent page fails: the warmup URL MUST be an agent route.

## Migrated from
Replaces `skills/help-center-article/hc_article.py`, which is preserved for backward compatibility but now delegates here.
