# claude-skills

Portable Claude skills authored for the Butler Button / VELTM Tours stack. Each skill lives under `skills/<name>/` with a `SKILL.md` (behavior contract) and scripts.

## Skills

| Skill | Purpose |
|-------|---------|
| [zoho-sessions](skills/zoho-sessions/) | Per-product authenticated session adapters (Desk + Sites live; CRM stub). Shared dependency. |
| [zoho-desk-kb](skills/zoho-desk-kb/) | CRUD for Zoho Desk KB articles — list, tree, create, update, trash. |
| [github-pages-inject-bump](skills/github-pages-inject-bump/) | One-call commit + push + bump `?v=N` in Zoho Sites header + publish + verify. |
| [help-center-article](skills/help-center-article/) | DEPRECATED — use `zoho-desk-kb`. |

## Install

```bash
git clone https://github.com/lobodotstreehouse/claude-skills.git
cd claude-skills
pip install playwright pycookiecheat
python3 -m playwright install chromium
```

Each skill's `SKILL.md` has product-specific usage and gotcha lists. Start with `zoho-sessions/SKILL.md` if you're going to build anything new against a Zoho product.

## Design notes

- **There is no unified `ZohoSession`.** Desk (cookie + `x-zcsrf-token`), Sites (cookie + `$X.post`), and CRM (OAuth Bearer) all use different auth surfaces. The `zoho-sessions` package ships per-product adapters, not a common abstraction.
- **Sites reads use `fetch`; Sites writes use `$X.post`.** Empirically verified — fetch-POST returns `INVALID_TICKET`.
- Every skill encodes the disproven gotchas from discovery in its `SKILL.md`. Read them before re-deriving anything.
