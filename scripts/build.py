#!/usr/bin/env python3
"""Build data/manifest.json, briefing.md, and inline snapshots inside index.html.

Reads individual project JSON files from data/projects/*.json so independent
projects never hit merge conflicts, scans assets/avatars/ for the sprite gallery
with accurate `in_use` / `used_by` tracking, validates schema fields (including
optional `progress` and `tags`), builds a unified cross-project `activity_log`,
and writes:
  - data/manifest.json
  - briefing.md (zero-JS Markdown digest for Gemini / web-fetching agents)
  - BUILD:DATA and BUILD:NOSCRIPT blocks inside index.html
"""

from __future__ import annotations

from datetime import date, datetime, timezone
import html
import json
from pathlib import Path
import re
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
PROJECTS_DIR = REPO_ROOT / "data" / "projects"
MANIFEST_PATH = REPO_ROOT / "data" / "manifest.json"
BRIEFING_PATH = REPO_ROOT / "briefing.md"
INDEX_PATH = REPO_ROOT / "index.html"
AVATARS_DIR = REPO_ROOT / "assets" / "avatars"

DASHBOARD_URL = "https://robjay424.github.io/project-dashboard/"
BRIEFING_URL = f"{DASHBOARD_URL}briefing.md"
REPO_URL = "https://github.com/RobJay424/project-dashboard"

VALID_STATUSES = {"pending_on_me", "active", "blocked", "paused", "done"}
STATUS_ORDER = {
    "pending_on_me": 0,
    "blocked": 1,
    "active": 2,
    "paused": 3,
    "done": 4,
}
STATUS_LABELS = {
    "pending_on_me": "Pending on Me",
    "active": "Active",
    "blocked": "Blocked",
    "paused": "Paused",
    "done": "Done",
}
PRIORITY_ORDER = {"high": 0, "medium": 1, "low": 2}
REQUIRED_FIELDS = {"id", "name", "avatar", "status", "summary", "history", "updated_at"}


def parse_iso_date(value: str | None) -> date | None:
    if not value:
        return None
    raw = str(value).strip()
    try:
        if "T" in raw:
            return datetime.fromisoformat(raw.replace("Z", "+00:00")).date()
        return date.fromisoformat(raw[:10])
    except ValueError:
        return None


def pretty_sprite_name(stem: str) -> str:
    return " ".join(part.capitalize() for part in re.split(r"[-_]+", stem) if part)


def parse_progress(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        num = int(round(float(value)))
    except (TypeError, ValueError):
        return None
    return max(0, min(100, num))


def parse_tags(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    seen: set[str] = set()
    cleaned: list[str] = []
    for item in value:
        tag = re.sub(r"\s+", "-", str(item).strip().lower().lstrip("#"))
        tag = re.sub(r"[^a-z0-9\-_]", "", tag)
        if tag and tag not in seen:
            seen.add(tag)
            cleaned.append(tag)
    return cleaned


def scan_avatar_gallery(projects: list[dict[str, Any]]) -> list[dict[str, Any]]:
    usage: dict[str, list[str]] = {}
    for p in projects:
        avatar_path = p["avatar"].lstrip("./")
        usage.setdefault(avatar_path, []).append(p["name"])

    gallery: list[dict[str, Any]] = []
    if not AVATARS_DIR.exists():
        return gallery
    pngs = sorted(AVATARS_DIR.rglob("*.png"))
    for path in pngs:
        rel = path.relative_to(REPO_ROOT).as_posix()
        used_by = usage.get(rel, [])
        in_use = len(used_by) > 0
        gallery.append(
            {
                "id": path.stem,
                "name": pretty_sprite_name(path.stem),
                "path": rel,
                "category": "active" if in_use else "gallery",
                "in_use": in_use,
                "used_by": used_by,
            }
        )
    return gallery


def load_projects(today: date) -> list[dict[str, Any]]:
    projects: list[dict[str, Any]] = []
    if not PROJECTS_DIR.exists():
        raise FileNotFoundError(f"Missing projects directory: {PROJECTS_DIR}")

    for path in sorted(PROJECTS_DIR.glob("*.json")):
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)

        missing = REQUIRED_FIELDS - set(data.keys())
        if missing:
            raise ValueError(f"{path.name} missing required fields: {sorted(missing)}")

        status = data["status"]
        if status not in VALID_STATUSES:
            raise ValueError(f"{path.name} has invalid status {status!r}; expected {sorted(VALID_STATUSES)}")

        pending = data.get("pending_on_me") or {}
        is_pending = bool(pending.get("is_pending", status == "pending_on_me"))
        since_str = pending.get("since")
        since_date = parse_iso_date(since_str)
        days_pending = max(0, (today - since_date).days) if (is_pending and since_date) else None
        priority = str(pending.get("priority") or "low").lower()
        if priority not in PRIORITY_ORDER:
            priority = "low"

        history = list(data.get("history") or [])
        history.sort(key=lambda h: str(h.get("date") or ""), reverse=True)

        github_repo = str(data.get("github_repo") or "").strip()
        if not github_repo:
            for lk in data.get("links") or []:
                m = re.match(r"^https?://github\.com/([^/]+/[^/#?]+?)(?:\.git)?/?$", str(lk.get("url") or "").strip())
                if m:
                    github_repo = m.group(1)
                    break

        normalized = {
            "id": str(data["id"]),
            "name": str(data["name"]),
            "tagline": str(data.get("tagline") or ""),
            "avatar": str(data["avatar"]),
            "accent": str(data.get("accent") or "#8b5cf6"),
            "github_repo": github_repo or None,
            "last_synced_sha": str(data.get("last_synced_sha") or "").strip() or None,
            "status": status,
            "status_label": STATUS_LABELS[status],
            "progress": parse_progress(data.get("progress")),
            "tags": parse_tags(data.get("tags")),
            "pending_on_me": {
                "is_pending": is_pending,
                "action_needed": str(pending.get("action_needed") or "").strip(),
                "since": since_str if is_pending else None,
                "priority": priority,
                "days_pending": days_pending,
            },
            "summary": str(data["summary"]).strip(),
            "links": list(data.get("links") or []),
            "history": history,
            "updated_at": str(data["updated_at"]),
            "updated_date": str(data["updated_at"])[:10],
        }
        projects.append(normalized)

    def sort_key(p: dict[str, Any]) -> tuple[Any, ...]:
        pend = p["pending_on_me"]
        is_pend_rank = 0 if pend["is_pending"] else 1
        status_rank = STATUS_ORDER.get(p["status"], 9)
        prio_rank = PRIORITY_ORDER.get(pend["priority"], 9) if pend["is_pending"] else 9
        oldest_since = pend["since"] or "9999-99-99"
        upd = p["updated_at"]
        upd_inv = "".join(chr(255 - ord(c)) if ord(c) < 256 else c for c in upd.ljust(32))
        return (is_pend_rank, status_rank, prio_rank, oldest_since, upd_inv, p["name"].lower())

    projects.sort(key=sort_key)
    return projects


def build_activity_log(projects: list[dict[str, Any]]) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for p in projects:
        for idx, h in enumerate(p.get("history") or []):
            events.append(
                {
                    "date": str(h.get("date") or ""),
                    "title": str(h.get("title") or "Update"),
                    "note": str(h.get("note") or ""),
                    "project_id": p["id"],
                    "project_name": p["name"],
                    "project_avatar": p["avatar"],
                    "project_accent": p["accent"],
                    "project_status": p["status"],
                    "_seq": -idx,
                }
            )
    events.sort(key=lambda e: (e["date"], e["_seq"]), reverse=True)
    for e in events:
        e.pop("_seq", None)
    return events


def compute_counts(projects: list[dict[str, Any]]) -> dict[str, int]:
    counts = {
        "total": len(projects),
        "pending_on_me": 0,
        "active": 0,
        "blocked": 0,
        "paused": 0,
        "done": 0,
    }
    for p in projects:
        status = p["status"]
        if status in counts:
            counts[status] += 1
        if p["pending_on_me"]["is_pending"] and status != "pending_on_me":
            counts["pending_on_me"] += 1
    return counts


def format_days(days: int | None) -> str:
    if days is None:
        return "—"
    if days == 0:
        return "today"
    if days == 1:
        return "1 day"
    return f"{days} days"


def render_briefing_md(manifest: dict[str, Any]) -> str:
    lines: list[str] = [
        "# Antigravity Project Dashboard — Morning Briefing",
        "",
        f"**Last Updated:** {manifest['generated_at'][:10]} ({manifest['generated_at']})",
        f"**Visual Dashboard:** {DASHBOARD_URL}",
        f"**Total Projects:** {manifest['counts']['total']} · "
        f"**Pending on You:** {manifest['counts']['pending_on_me']} · "
        f"**Active:** {manifest['counts']['active']} · "
        f"**Blocked:** {manifest['counts']['blocked']} · "
        f"**Paused:** {manifest['counts']['paused']} · "
        f"**Done:** {manifest['counts']['done']}",
        "",
        "## Pending on You",
        "",
    ]

    pending_projects = [p for p in manifest["projects"] if p["pending_on_me"]["is_pending"]]
    if pending_projects:
        for p in pending_projects:
            pend = p["pending_on_me"]
            waiting = format_days(pend.get("days_pending"))
            if pend.get("since"):
                since_txt = f" (since {pend['since']})" if waiting == "today" else f" (since {pend['since']}, waiting {waiting})"
            else:
                since_txt = ""
            lines.append(
                f"- **[{pend['priority'].upper()}] {p['name']}**{since_txt}: "
                f"{pend['action_needed'] or 'Review project status'}"
            )
    else:
        lines.append("- Nothing is currently pending on you. All clear!")

    lines.extend(
        [
            "",
            "## Project Overview",
            "",
            "| Project | Status | Progress | Pending on Me | Last Updated | Summary |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
    )

    for p in manifest["projects"]:
        pend = p["pending_on_me"]
        pend_col = f"Yes ({pend['priority']}) — {pend['action_needed']}" if pend["is_pending"] else "No"
        prog_col = f"{p['progress']}%" if p.get("progress") is not None else "—"
        deep_url = f"{DASHBOARD_URL}#project={p['id']}"
        safe_summary = p["summary"].replace("|", "\\|")
        safe_pend = pend_col.replace("|", "\\|")
        lines.append(
            f"| **[{p['name']}]({deep_url})** | {p['status_label']} | {prog_col} | {safe_pend} | {p['updated_date']} | {safe_summary} |"
        )

    lines.extend(["", "## Brief Project Histories", ""])
    for p in manifest["projects"]:
        prog_suffix = f" · {p['progress']}%" if p.get("progress") is not None else ""
        lines.append(f"### {p['name']} ({p['status_label']}{prog_suffix})")
        if p["tagline"]:
            lines.append(f"*{p['tagline']}*")
        if p.get("tags"):
            lines.append("Tags: " + ", ".join(f"`#{t}`" for t in p["tags"]))
        lines.append("")
        lines.append(p["summary"])
        lines.append("")
        lines.append(f"- Link — [Open on Dashboard]({DASHBOARD_URL}#project={p['id']})")
        for link in p["links"]:
            lines.append(f"- Link — [{link['label']}]({link['url']})")
        for entry in p["history"][:5]:
            lines.append(f"- **{entry['date']} — {entry['title']}:** {entry['note']}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def render_noscript_html(manifest: dict[str, Any]) -> str:
    pending_items = []
    for p in manifest["projects"]:
        if p["pending_on_me"]["is_pending"]:
            pend = p["pending_on_me"]
            pending_items.append(
                f"<li><strong>[{html.escape(pend['priority'].upper())}] {html.escape(p['name'])}:</strong> "
                f"{html.escape(pend['action_needed'])}</li>"
            )
    pending_html = "".join(pending_items) if pending_items else "<li>No items pending on you right now.</li>"

    project_cards = []
    for p in manifest["projects"]:
        hist_html = "".join(
            f"<li><strong>{html.escape(str(h['date']))} — {html.escape(str(h['title']))}:</strong> {html.escape(str(h['note']))}</li>"
            for h in p["history"][:5]
        )
        prog_txt = f" · {p['progress']}%" if p.get("progress") is not None else ""
        project_cards.append(
            f"<article><h3>{html.escape(p['name'])} ({html.escape(p['status_label'])}{html.escape(prog_txt)})</h3>"
            f"<p>{html.escape(p['summary'])}</p><ul>{hist_html}</ul></article>"
        )

    return (
        "<section class=\"noscript-briefing\">"
        f"<h2>Antigravity Project Briefing ({html.escape(manifest['generated_at'][:10])})</h2>"
        "<p>Enable JavaScript for the interactive 32-bit pixel dashboard, or read "
        "<a href=\"briefing.md\">briefing.md</a>.</p>"
        f"<h3>Pending on You</h3><ul>{pending_html}</ul>"
        f"{''.join(project_cards)}"
        "</section>"
    )


def inject_marker_block(content: str, start_marker: str, end_marker: str, payload: str) -> str:
    pattern = re.compile(
        re.escape(start_marker) + r".*?" + re.escape(end_marker),
        flags=re.DOTALL,
    )
    replacement = f"{start_marker}\n{payload}\n{end_marker}"
    if not pattern.search(content):
        raise ValueError(f"Could not find marker block {start_marker} .. {end_marker} in index.html")
    return pattern.sub(lambda _: replacement, content, count=1)


def main() -> None:
    now_utc = datetime.now(timezone.utc)
    today = now_utc.date()
    projects = load_projects(today)
    counts = compute_counts(projects)
    avatar_gallery = scan_avatar_gallery(projects)
    activity_log = build_activity_log(projects)

    manifest: dict[str, Any] = {
        "schema_version": "1.6",
        "title": "Antigravity Project Dashboard",
        "dashboard_url": DASHBOARD_URL,
        "briefing_url": BRIEFING_URL,
        "repo_url": REPO_URL,
        "generated_at": now_utc.replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "counts": counts,
        "projects": projects,
        "activity_log": activity_log,
        "avatar_gallery": avatar_gallery,
    }

    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(
        f"Wrote {MANIFEST_PATH.relative_to(REPO_ROOT)} "
        f"({counts['total']} projects, {len(activity_log)} log entries, {len(avatar_gallery)} sprites)"
    )

    briefing = render_briefing_md(manifest)
    BRIEFING_PATH.write_text(briefing, encoding="utf-8")
    print(f"Wrote {BRIEFING_PATH.relative_to(REPO_ROOT)}")

    if INDEX_PATH.exists():
        html_text = INDEX_PATH.read_text(encoding="utf-8")
        json_blob = json.dumps(manifest, separators=(",", ":")).replace("</", "<\\/")
        data_block = f"  <script>\n    window.__DASHBOARD_MANIFEST__ = {json_blob};\n  </script>"
        noscript_block = f"  <noscript>\n    {render_noscript_html(manifest)}\n  </noscript>"
        updated = inject_marker_block(html_text, "<!-- BUILD:DATA_START -->", "<!-- BUILD:DATA_END -->", data_block)
        updated = inject_marker_block(
            updated,
            "<!-- BUILD:NOSCRIPT_START -->",
            "<!-- BUILD:NOSCRIPT_END -->",
            noscript_block,
        )
        INDEX_PATH.write_text(updated, encoding="utf-8")
        print(f"Injected manifest & noscript summary into {INDEX_PATH.relative_to(REPO_ROOT)}")
    else:
        print("Skipped index.html injection (file not created yet).")


if __name__ == "__main__":
    main()
