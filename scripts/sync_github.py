#!/usr/bin/env python3
"""Pull new commits from tracked GitHub repos and auto-discover new public repos.

Reads `data/sync_config.json`, queries GitHub via `gh api` (falling back to the
unauthenticated public REST API if `gh` is unavailable), updates matching project
JSON files under `data/projects/*.json` with unseen commits, auto-creates a new
project card for any newly discovered non-ignored repo, rebuilds the dashboard
(`scripts/build.py`), and optionally refreshes the paired Google Doc
(`scripts/sync_gdoc.py --find-by-title`).

Usage:
    python3 scripts/sync_github.py
    python3 scripts/sync_github.py --always-build
    python3 scripts/sync_github.py --sync-gdoc
    python3 scripts/sync_github.py --dry-run
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Any
import urllib.error
import urllib.request

REPO_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = REPO_ROOT / "data" / "sync_config.json"
PROJECTS_DIR = REPO_ROOT / "data" / "projects"
AVATARS_DIR = REPO_ROOT / "assets" / "avatars"
GALLERY_DIR = AVATARS_DIR / "gallery"
ACCENT_CYCLE = ["#22d3ee", "#10b981", "#f59e0b", "#8b5cf6", "#fb7185", "#60a5fa"]


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", str(text).lower().strip())
    return slug.strip("-")[:48] or "new-project"


def gh_get_json(endpoint: str) -> Any:
    """Fetch JSON from GitHub REST API via `gh api`, falling back to urllib."""
    path = endpoint.lstrip("/")
    if shutil.which("gh"):
        proc = subprocess.run(
            ["gh", "api", path],
            capture_output=True,
            text=True,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return json.loads(proc.stdout)

    url = f"https://api.github.com/{path}"
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "antigravity-project-dashboard-sync/1.6",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code in (404, 409):
            return []
        raise


def list_owner_repos(owner: str) -> list[dict[str, Any]]:
    try:
        data = gh_get_json(f"users/{owner}/repos?per_page=100&sort=pushed")
        return data if isinstance(data, list) else []
    except Exception as exc:
        print(f"Warning: could not list repos for {owner}: {exc}", file=sys.stderr)
        return []


def fetch_commits(full_name: str, per_page: int = 10) -> list[dict[str, Any]]:
    try:
        data = gh_get_json(f"repos/{full_name}/commits?per_page={per_page}")
        return data if isinstance(data, list) else []
    except Exception as exc:
        print(f"Warning: could not fetch commits for {full_name}: {exc}", file=sys.stderr)
        return []


def pick_unused_sprite(used_avatars: set[str]) -> str:
    if GALLERY_DIR.exists():
        for png in sorted(GALLERY_DIR.glob("*.png")):
            rel = png.relative_to(REPO_ROOT).as_posix()
            if rel not in used_avatars:
                return rel
    return "assets/avatars/gallery/rocket-pup.png"


def format_commit_entry(commit: dict[str, Any], full_name: str) -> dict[str, str]:
    sha7 = str(commit.get("sha") or "")[:7]
    commit_obj = commit.get("commit") or {}
    author_obj = commit_obj.get("author") or {}
    date_iso = str(author_obj.get("date") or datetime.now(timezone.utc).isoformat())
    author_name = str(author_obj.get("name") or (commit.get("author") or {}).get("login") or "GitHub")
    raw_msg = str(commit_obj.get("message") or "Commit").strip()
    subject = raw_msg.splitlines()[0].strip()[:90]
    title = f"{subject} ({sha7})" if sha7 and sha7 not in subject else subject
    return {
        "date": date_iso[:10],
        "title": title,
        "note": f"Commit by {author_name} on {full_name}.",
    }


def history_contains_sha(history: list[dict[str, Any]], sha7: str) -> bool:
    if not sha7:
        return False
    low = sha7.lower()
    for entry in history:
        blob = f"{entry.get('title', '')} {entry.get('note', '')}".lower()
        if low in blob:
            return True
    return False


def sync_existing_project(
    project_path: Path,
    full_name: str,
    commits: list[dict[str, Any]],
    dry_run: bool,
) -> bool:
    data = json.loads(project_path.read_text(encoding="utf-8"))
    history = list(data.get("history") or [])
    last_sha = str(data.get("last_synced_sha") or "").strip().lower()
    existing_updated = str(data.get("updated_at") or "")

    unseen: list[dict[str, str]] = []
    newest_sha = ""
    newest_date = ""
    for idx, c in enumerate(commits):
        sha7 = str(c.get("sha") or "")[:7]
        c_date = str(((c.get("commit") or {}).get("author") or {}).get("date") or "")
        if idx == 0:
            newest_sha = sha7
            newest_date = c_date
        if last_sha and sha7.lower().startswith(last_sha[:7]):
            break
        if history_contains_sha(history, sha7):
            continue
        unseen.append(format_commit_entry(c, full_name))

    changed = False
    if data.get("github_repo") != full_name:
        data["github_repo"] = full_name
        changed = True

    if unseen:
        # Keep manually curated milestones; prepend new commits cleanly (cap at 20)
        data["history"] = (unseen + history)[:20]
        changed = True
        print(f"[{project_path.stem}] +{len(unseen)} new commit(s) from {full_name}")

    if newest_sha and newest_sha != data.get("last_synced_sha"):
        data["last_synced_sha"] = newest_sha
        changed = True

    if newest_date and newest_date > existing_updated:
        data["updated_at"] = newest_date
        changed = True

    if changed and not dry_run:
        project_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return changed


def create_discovered_project(
    repo: dict[str, Any],
    used_avatars: set[str],
    dry_run: bool,
) -> Path | None:
    full_name = str(repo.get("full_name") or "")
    name = str(repo.get("name") or full_name.split("/")[-1])
    slug = slugify(name)
    out_path = PROJECTS_DIR / f"{slug}.json"
    if out_path.exists():
        return None

    avatar = pick_unused_sprite(used_avatars)
    used_avatars.add(avatar)
    accent = ACCENT_CYCLE[len(used_avatars) % len(ACCENT_CYCLE)]
    commits = fetch_commits(full_name, per_page=5)
    history = [format_commit_entry(c, full_name) for c in commits[:5]]
    pushed_at = str(repo.get("pushed_at") or datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"))
    newest_sha = str(commits[0].get("sha") or "")[:7] if commits else ""
    desc = str(repo.get("description") or f"GitHub repository {full_name} auto-discovered by sync_github.py.").strip()
    lang = str(repo.get("language") or "").strip().lower()
    tags = ["github"] + ([slugify(lang)] if lang else [])

    entry: dict[str, Any] = {
        "id": slug,
        "name": name,
        "tagline": desc[:78],
        "avatar": avatar,
        "accent": accent,
        "github_repo": full_name,
        "last_synced_sha": newest_sha or None,
        "status": "active",
        "progress": 20,
        "tags": tags,
        "pending_on_me": {
            "is_pending": False,
            "action_needed": "",
            "since": None,
            "priority": "low",
        },
        "summary": desc,
        "links": [
            {"label": "GitHub Repo", "url": str(repo.get("html_url") or f"https://github.com/{full_name}")}
        ],
        "history": history or [
            {
                "date": pushed_at[:10],
                "title": "Repository discovered on GitHub",
                "note": f"Auto-added {full_name} to the Antigravity Project Dashboard.",
            }
        ],
        "updated_at": pushed_at,
    }
    print(f"[auto-discover] New repo {full_name} -> {out_path.relative_to(REPO_ROOT)} ({avatar})")
    if not dry_run:
        out_path.write_text(json.dumps(entry, indent=2) + "\n", encoding="utf-8")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync GitHub repos & commits into dashboard JSONs.")
    parser.add_argument("--config", type=Path, default=CONFIG_PATH)
    parser.add_argument("--always-build", action="store_true", help="Run scripts/build.py even if no new commits were found")
    parser.add_argument("--sync-gdoc", action="store_true", help="Run scripts/sync_gdoc.py --find-by-title after building")
    parser.add_argument("--dry-run", action="store_true", help="Preview changes without modifying files")
    args = parser.parse_args()

    config = json.loads(args.config.read_text(encoding="utf-8"))
    owner = str(config.get("owner") or "RobJay424")
    ignore_repos = {str(r).lower() for r in (config.get("ignore_repos") or [])}
    repo_map: dict[str, str] = {str(k): str(v) for k, v in (config.get("repo_map") or {}).items()}
    repo_map_lower = {k.lower(): v for k, v in repo_map.items()}
    auto_discover = bool(config.get("auto_discover_public", True))

    # Track currently used avatars & map any json github_repo fields
    used_avatars: set[str] = set()
    for p in sorted(PROJECTS_DIR.glob("*.json")):
        obj = json.loads(p.read_text(encoding="utf-8"))
        if obj.get("avatar"):
            used_avatars.add(str(obj["avatar"]))
        if obj.get("github_repo") and str(obj["github_repo"]).lower() not in repo_map_lower:
            repo_map[str(obj["github_repo"])] = p.stem
            repo_map_lower[str(obj["github_repo"]).lower()] = p.stem

    any_changed = False
    for full_name, project_id in repo_map.items():
        if full_name.lower() in ignore_repos:
            continue
        project_path = PROJECTS_DIR / f"{project_id}.json"
        if not project_path.exists():
            print(f"Skipping {full_name}: missing {project_path.relative_to(REPO_ROOT)}")
            continue
        commits = fetch_commits(full_name, per_page=10)
        if commits:
            if sync_existing_project(project_path, full_name, commits, dry_run=args.dry_run):
                any_changed = True
        else:
            print(f"[{project_id}] No commits returned for {full_name}")

    if auto_discover:
        for repo in list_owner_repos(owner):
            full_name = str(repo.get("full_name") or "")
            if not full_name:
                continue
            low = full_name.lower()
            if low in ignore_repos or low in repo_map_lower:
                continue
            created = create_discovered_project(repo, used_avatars, dry_run=args.dry_run)
            if created is not None:
                any_changed = True

    if not args.dry_run and (any_changed or args.always_build):
        subprocess.run([sys.executable, str(REPO_ROOT / "scripts" / "build.py")], check=True)
        if args.sync_gdoc:
            subprocess.run([sys.executable, str(REPO_ROOT / "scripts" / "sync_gdoc.py"), "--find-by-title"], check=True)
    elif args.dry_run:
        print(f"Dry run complete (changes detected: {any_changed}).")
    else:
        print("All tracked GitHub repos are already up to date.")


if __name__ == "__main__":
    main()
