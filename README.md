# Antigravity Project Dashboard

A retro-modern **32-bit pixel-art project status dashboard** (v1.5) hosted on GitHub Pages that also serves as a clean morning-briefing bridge for Gemini.

- **Live Dashboard:** https://robjay424.github.io/project-dashboard/
- **Static Briefing (no JS):** https://robjay424.github.io/project-dashboard/briefing.md
- **Private Google Doc Bridge:** `Antigravity Projects — Live Status` (synced locally via `scripts/sync_gdoc.py`; doc ID is never committed to this public repo)

## Features (v1.5)

- **32×32 Pixel-Art Mascots (9-Sprite Pack):** Crisp transparent PNG avatars (`image-rendering: pixelated`) with live `!` (Pending on Me), `Zzz` (Paused), `●` (Active), and `★` (Done) badges.
- **Pending on You Spotlight + Live Waiting Counts:** Always calculates exact calendar days waiting right in the browser, sorted by priority and wait time.
- **Clickable Stat Chips & Dynamic Tab Favicon:** Jump straight to Pending/Active/All quests; the browser tab icon shows an amber `!` badge whenever anything waits on you.
- **Segmented RPG Progress Bars & Tag Pills:** Optional `progress` (`0–100%`) and clickable `#tags` on each card.
- **Cards | Activity Log Switcher:** Toggle between the project quest grid and a unified cross-project chronological activity feed.
- **New Quest Forge Builder (`N`):** Interactive modal with live card preview, accent swatches, 9-sprite picker, and one-click Copy Antigravity Prompt, Copy JSON, Download JSON, or GitHub New File link.
- **Morning Briefing Modal (`B`):** Preview the Gemini briefing in-app with one-click Copy Briefing Text and Copy Gemini Prompt buttons.
- **Deep Links (`#project=<id>`):** Share or bookmark direct links that jump to and highlight any project card.
- **Dark Arcade & Cozy Daylight Themes (`T`) + Optional Chiptune SFX:** Persisted locally (SFX off by default).
- **Per-Card Update Prompt Button:** One-click prompt to update any project from Antigravity.

## Adding or Updating a Project

Each project lives in its own JSON file under `data/projects/<slug>.json`:

```json
{
  "id": "my-project",
  "name": "My Project",
  "tagline": "Short one-line subtitle",
  "avatar": "assets/avatars/gallery/coffee-mug.png",
  "accent": "#8b5cf6",
  "status": "pending_on_me",
  "progress": 40,
  "tags": ["automation", "python"],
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

Valid statuses: `pending_on_me`, `active`, `blocked`, `paused`, `done`. `progress` (`0–100`) and `tags` are optional.

### Commands

```bash
# Sync new commits & auto-discover new public GitHub repos (+ optionally update Google Doc)
python3 scripts/sync_github.py --sync-gdoc

# Rebuild manifest.json, briefing.md, and inline index.html snapshot
python3 scripts/build.py

# Convert a new sprite image into a crisp 32x32 transparent PNG avatar
python3 scripts/pixelize_avatars.py --input raw.png --output assets/avatars/my-project.png

# Regenerate the 4 hand-crafted gallery sprites (shield-pal, coffee-mug, potion-flask, bonsai-bot)
python3 scripts/pixelize_avatars.py --craft-gallery

# Sync the built manifest into your private Google Doc (requires gdocs CLI)
python3 scripts/sync_gdoc.py --find-by-title
```

> **Optional Automation:** To auto-rebuild `manifest.json` and `briefing.md` when editing JSON files on GitHub, copy [`docs/optional-github-action.yml`](docs/optional-github-action.yml) to `.github/workflows/build-dashboard.yml`.

## Gemini Morning Update Prompt

> During my morning update, check my Google Doc titled "Antigravity Projects — Live Status" (and optionally https://robjay424.github.io/project-dashboard/briefing.md). Summarize any Antigravity projects currently marked "Pending on Me" first with the exact action needed and how long they have been waiting, then give a brief 1-line status recap for the remaining projects.

## Privacy Note

Because free GitHub Pages sites are public, keep project summaries in `data/projects/*.json` high-level and never commit secrets, tokens, or private document IDs.
