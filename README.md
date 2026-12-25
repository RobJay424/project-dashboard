# Antigravity Project Dashboard

A retro-modern **32-bit pixel-art project status dashboard** hosted on GitHub Pages that also serves as a clean morning-briefing bridge for Gemini.

- **Live Dashboard:** https://robjay424.github.io/project-dashboard/
- **Static Briefing (no JS):** https://robjay424.github.io/project-dashboard/briefing.md
- **Private Google Doc Bridge:** `Antigravity Projects — Live Status` (synced locally via `scripts/sync_gdoc.py`; doc ID is never committed to this public repo)

## Features

- **32×32 Pixel-Art Mascots:** Crisp transparent PNG avatars (`image-rendering: pixelated`) with live `!` (Pending on Me), `Zzz` (Paused), `●` (Active), and `★` (Done) badges.
- **Pending on You Spotlight:** Highlights every project waiting on your decision, its priority, and how many days it has been waiting.
- **Brief History Timelines:** Expandable chronological updates per project.
- **Dark Arcade & Cozy Daylight Themes:** Persisted locally with instant switching.
- **Sprite Box Gallery:** Browse ready-to-use 32×32 avatars and click to copy their path.
- **Gemini Morning Prompt Button:** One-click copy for your morning routine prompt.

## Adding or Updating a Project

Each project lives in its own JSON file under `data/projects/<slug>.json`:

```json
{
  "id": "my-project",
  "name": "My Project",
  "tagline": "Short one-line subtitle",
  "avatar": "assets/avatars/gallery/wizard-cat.png",
  "accent": "#8b5cf6",
  "status": "pending_on_me",
  "pending_on_me": {
    "is_pending": true,
    "action_needed": "Review PR or choose design direction",
    "since": "2026-12-25",
    "priority": "high"
  },
  "summary": "Concise current state of the project.",
  "links": [
    { "label": "GitHub Repo", "url": "https://github.com/RobJay424/my-project" }
  ],
  "history": [
    {
      "date": "2026-12-25",
      "title": "Milestone title",
      "note": "Brief summary of what changed."
    }
  ],
  "updated_at": "2026-12-25T23:20:00Z"
}
```

Valid statuses: `pending_on_me`, `active`, `blocked`, `paused`, `done`.

### Commands

```bash
# Rebuild manifest.json, briefing.md, and inline index.html snapshot
python3 scripts/build.py

# Convert a new sprite image into a crisp 32x32 transparent PNG avatar
python3 scripts/pixelize_avatars.py --input raw.png --output assets/avatars/my-project.png

# Sync the built manifest into your private Google Doc (requires gdocs CLI)
python3 scripts/sync_gdoc.py --find-by-title
```

> **Optional Automation:** To auto-rebuild `manifest.json` and `briefing.md` when editing JSON files on GitHub, copy [`docs/optional-github-action.yml`](docs/optional-github-action.yml) to `.github/workflows/build-dashboard.yml`.

## Gemini Morning Update Prompt

> During my morning update, check my Google Doc titled "Antigravity Projects — Live Status" (and optionally https://robjay424.github.io/project-dashboard/briefing.md). Summarize any Antigravity projects currently marked "Pending on Me" first with the exact action needed and how long they have been waiting, then give a brief 1-line status recap for the remaining projects.

## Privacy Note

Because free GitHub Pages sites are public, keep project summaries in `data/projects/*.json` high-level and never commit secrets, tokens, or private document IDs.
