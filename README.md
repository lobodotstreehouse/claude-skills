# claude-skills

Portable Claude skills authored for the Butler Button / VELTM Tours stack. Each skill lives under `skills/<name>/` with a `SKILL.md` (behavior contract) and any scripts it needs.

## Skills

| Skill | Purpose |
|-------|---------|
| [help-center-article](skills/help-center-article/) | Create, update, and trash Zoho Desk KB articles for the Butler Button portal without using the Zoho UI. |

## Install

```bash
git clone https://github.com/lobodotstreehouse/claude-skills.git
cd claude-skills/skills/help-center-article
pip install playwright pycookiecheat
python3 -m playwright install chromium
python3 hc_article.py list
```
