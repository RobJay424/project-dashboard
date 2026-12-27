---
name: update-project-dashboard
description: Update, add, or sync projects on the user's Antigravity Project Dashboard (GitHub Pages at robjay424.github.io/project-dashboard) and its paired Gemini morning-briefing Google Doc ("Antigravity Projects — Live Status"). Use whenever the user asks to update the dashboard, log project progress, add a new project or 32-bit pixel avatar, toggle "pending on me", or refresh Gemini's morning project briefing.
---

# Update Project Dashboard

Update the central **Antigravity Project Dashboard** repository (`RobJay424/project-dashboard`) and keep the private Google Doc **`Antigravity Projects — Live Status`** in sync for Gemini's morning updates.

> **Privacy rule:** The GitHub Pages dashboard (`RobJay424/project-dashboard`) is **public**. Keep project notes high-level and **never** commit secrets, tokens, credentials, or the private Google Doc ID/URL to the repository.

## 1. Sync the Repository

Check if `/home/antigravity/RobJay424/project-dashboard` already exists; if not, clone it with `gh repo clone RobJay424/project-dashboard /home/antigravity/RobJay424/project-dashboard` (after `gh auth status`). Pull latest `main` and create a short feature branch (e.g., `chore/update-<slug>`):

```bash
git checkout main && git pull --ff-only origin main
git checkout -b chore/update-<slug>
```

## 2. Edit or Create `data/projects/<slug>.json`

One JSON file lives per project under `data/projects/`:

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
    "action_needed": "Exact decision, review, or input needed from user",
    "since": "2026-12-25",
    "priority": "high"
  },
  "summary": "Concise 1-2 sentence current status.",
  "links": [
    { "label": "GitHub Repo", "url": "https://github.com/RobJay424/my-project" }
  ],
  "history": [
    {
      "date": "2026-12-25",
      "title": "Short milestone title",
      "note": "Brief summary of what changed."
    }
  ],
  "updated_at": "2026-12-25T23:20:00Z"
}
```

- Valid `status` values: `pending_on_me`, `active`, `blocked`, `paused`, `done`.
- Valid `priority` values: `high`, `medium`, `low`.
- Optional fields: `progress` (integer `0–100`) and `tags` (lowercase string array).
- Append new milestones to `history` with today's ISO date (`YYYY-MM-DD`) and update `updated_at` (ISO 8601 UTC).
- When `pending_on_me.is_pending` becomes `false`, clear `action_needed` to `""` and `since` to `null`.

### Choosing a 32×32 Pixel Avatar (10-Sprite Pack)

- Currently in use: `assets/avatars/project-dashboard.png`, `assets/avatars/drill-haven.png`
- Ready in gallery:
  - `assets/avatars/gallery/slime-knight.png`
  - `assets/avatars/gallery/retro-camera.png`
  - `assets/avatars/gallery/wizard-cat.png`
  - `assets/avatars/gallery/rocket-pup.png`
  - `assets/avatars/gallery/shield-pal.png`
  - `assets/avatars/gallery/coffee-mug.png`
  - `assets/avatars/gallery/potion-flask.png`
  - `assets/avatars/gallery/bonsai-bot.png`

To add a brand-new 32×32 transparent avatar from a sprite image:
```bash
python3 scripts/pixelize_avatars.py --input /path/to/raw.png --output assets/avatars/<slug>.png
```

## 3. Sync GitHub Commits & Rebuild Artifacts

```bash
# Optional: pull new commits & discover new public repos automatically
python3 scripts/sync_github.py --always-build

# Or rebuild directly after editing JSON manually
python3 scripts/build.py
```

This regenerates `data/manifest.json` (including `activity_log` and accurate sprite `in_use`/`used_by` tracking), `briefing.md`, and the inline snapshots inside `index.html`.

## 4. Commit, Push, PR & Merge

```bash
git add data/ assets/ briefing.md index.html
git commit -m "chore: update <slug> project status"
git push -u origin chore/update-<slug>
gh pr create -R RobJay424/project-dashboard --base main --head chore/update-<slug> --title "Update <slug> status" --body "Updates project dashboard status and rebuilds manifest/briefing."
gh pr merge <PR_NUM> -R RobJay424/project-dashboard --squash --delete-branch
```

If GraphQL writes return HTTP 403, fall back to `gh api -X POST repos/RobJay424/project-dashboard/pulls ...` and `gh api -X PUT repos/RobJay424/project-dashboard/pulls/<PR_NUM>/merge`.

## 5. Sync the Google Doc (`Antigravity Projects — Live Status`)

```bash
python3 scripts/sync_gdoc.py --find-by-title
```

Report back:
- Visual dashboard: https://robjay424.github.io/project-dashboard/
- Static briefing: https://robjay424.github.io/project-dashboard/briefing.md
- Confirmation that `Antigravity Projects — Live Status` in Google Docs was refreshed.
