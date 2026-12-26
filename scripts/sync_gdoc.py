#!/usr/bin/env python3
"""Sync data/manifest.json into the pinned Google Doc for Gemini morning updates.

Uses `gdocs mutate batch DOC_ID --replace-all -f <temp.json>` so the Google Doc
stays cleanly styled, scannable, and up to date with GitHub Pages — without ever
committing private Google Doc IDs into this public repository.

Usage:
    python3 scripts/sync_gdoc.py --doc-id <DOCUMENT_ID>
    python3 scripts/sync_gdoc.py --find-by-title
    python3 scripts/sync_gdoc.py --doc-id <DOCUMENT_ID> --dry-run /tmp/batch.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import tempfile
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
MANIFEST_PATH = REPO_ROOT / "data" / "manifest.json"
DEFAULT_DOC_TITLE = "Antigravity Projects — Live Status"

HEADING_COLOR = "#3F37C9"   # Indigo Innovation
BODY_COLOR = "#202124"
MUTED_COLOR = "#5f6368"
LINK_COLOR = "#1a73e8"
TABLE_HEADER_BG = "#EDE7F6"
TABLE_BORDER = "#dadce0"
FOOTER_COLOR = "#9aa0a6"

STATUS_CELL_COLORS = {
    "pending_on_me": "#fff2cc",  # Light yellow
    "active": "#d9ead3",         # Light green
    "done": "#d9ead3",           # Light green
    "blocked": "#f4cccc",        # Light red
    "paused": "#f1f3f4",         # Light gray
}


def format_days(days: int | None) -> str:
    if days is None:
        return "—"
    if days == 0:
        return "since today"
    if days == 1:
        return "waiting 1 day"
    return f"waiting {days} days"


def normal_run(text: str, **overrides: Any) -> dict[str, Any]:
    run: dict[str, Any] = {
        "text": text,
        "bold": False,
        "italic": False,
        "font_family": "Roboto",
        "font_size": 11,
        "text_color": BODY_COLOR,
    }
    run.update(overrides)
    return run


def build_batch_ops(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    projects: list[dict[str, Any]] = manifest.get("projects") or []
    counts: dict[str, int] = manifest.get("counts") or {}
    generated_at: str = str(manifest.get("generated_at") or "")
    gen_date = generated_at[:10] if generated_at else "today"
    dashboard_url = str(manifest.get("dashboard_url") or "https://robjay424.github.io/project-dashboard/")
    briefing_url = str(manifest.get("briefing_url") or f"{dashboard_url}briefing.md")
    repo_url = str(manifest.get("repo_url") or "https://github.com/RobJay424/project-dashboard")

    pending_projects = [p for p in projects if (p.get("pending_on_me") or {}).get("is_pending")]

    ops: list[dict[str, Any]] = [
        {
            "op": "set-default-style",
            "font_family": "Roboto",
            "font_size": 11,
            "text_color": BODY_COLOR,
            "line_spacing": 115,
        },
        {
            "op": "heading",
            "text": DEFAULT_DOC_TITLE,
            "level": "TITLE",
            "font_family": "Roboto",
            "font_size": 28,
            "bold": True,
            "text_color": HEADING_COLOR,
            "space_below": 6,
        },
        {
            "op": "rich-text",
            "font_size": 10,
            "runs": [
                normal_run(f"Updated: {gen_date}", font_size=10, text_color=MUTED_COLOR, bold=True),
                normal_run(
                    f"  •  {counts.get('total', 0)} {'project' if counts.get('total', 0) == 1 else 'projects'} "
                    f"({counts.get('pending_on_me', 0)} pending on you, "
                    f"{counts.get('active', 0)} active)  •  ",
                    font_size=10,
                    text_color=MUTED_COLOR,
                ),
                normal_run("Visual Dashboard", font_size=10, text_color=LINK_COLOR, url=dashboard_url),
                normal_run("  •  ", font_size=10, text_color=MUTED_COLOR),
                normal_run("Static Briefing (.md)", font_size=10, text_color=LINK_COLOR, url=briefing_url),
                normal_run("  •  ", font_size=10, text_color=MUTED_COLOR),
                normal_run("GitHub Repo", font_size=10, text_color=LINK_COLOR, url=repo_url),
            ],
        },
        {"op": "horizontal-rule"},
        {
            "op": "heading",
            "text": "1. Pending on You (Action Queue)",
            "level": "2",
            "font_family": "Roboto",
            "font_size": 18,
            "bold": True,
            "text_color": HEADING_COLOR,
            "space_above": 16,
            "space_below": 6,
        },
        {
            "op": "append",
            "text": (
                "This section highlights every Antigravity project currently waiting on your input, "
                "approval, or next commit so Gemini can surface blockers first during your morning briefing."
            ),
            "font_family": "Roboto",
            "font_size": 11,
            "text_color": BODY_COLOR,
        },
    ]

    if pending_projects:
        ops.append(
            {
                "op": "rich-text",
                "paragraph_bg_color": "#fef7e0",
                "runs": [
                    normal_run("Morning Summary: ", bold=True, font_size=10, text_color="#b45309"),
                    normal_run(
                        f"{len(pending_projects)} project{'s are' if len(pending_projects) != 1 else ' is'} "
                        "waiting on you right now. Prioritize the high-priority item at the top of the queue below.",
                        font_size=10,
                        text_color=BODY_COLOR,
                    ),
                ],
            }
        )
        for p in pending_projects:
            pend = p["pending_on_me"]
            prio = str(pend.get("priority") or "low").upper()
            wait_txt = format_days(pend.get("days_pending"))
            since_txt = f" ({wait_txt})" if wait_txt != "—" else ""
            prio_color = "#D93025" if prio == "HIGH" else ("#B45309" if prio == "MEDIUM" else MUTED_COLOR)
            ops.append(
                {
                    "op": "rich-text",
                    "bullet_preset": "BULLET_DISC_CIRCLE_SQUARE",
                    "runs": [
                        normal_run(f"[{prio}] ", bold=True, text_color=prio_color),
                        normal_run(f"{p['name']}", bold=True, text_color=BODY_COLOR),
                        normal_run(f"{since_txt}: {pend.get('action_needed') or 'Review project status.'}", text_color=BODY_COLOR),
                    ],
                }
            )
    else:
        ops.append(
            {
                "op": "rich-text",
                "paragraph_bg_color": "#e6f4ea",
                "runs": [
                    normal_run("All Clear: ", bold=True, font_size=10, text_color="#137333"),
                    normal_run("No projects are currently pending on you.", font_size=10, text_color=BODY_COLOR),
                ],
            }
        )

    # Section 2: Portfolio Table
    ops.extend(
        [
            {
                "op": "heading",
                "text": "2. Project Portfolio Overview",
                "level": "2",
                "font_family": "Roboto",
                "font_size": 18,
                "bold": True,
                "text_color": HEADING_COLOR,
                "space_above": 18,
                "space_below": 6,
            },
            {
                "op": "append",
                "text": (
                    "The table below mirrors the live GitHub Pages dashboard and tracks current status, "
                    "whether action is pending on you, last update date, and the high-level focus for each project."
                ),
                "font_family": "Roboto",
                "font_size": 11,
                "text_color": BODY_COLOR,
            },
        ]
    )

    table_data: list[list[str]] = [["Project", "Status", "Pending on Me", "Last Updated", "Current Focus"]]
    table_cell_colors: list[list[str]] = [[""]]
    table_cell_bold: list[list[bool]] = [[True]]
    table_cell_urls: list[list[str]] = [[""]]

    for p in projects:
        pend = p.get("pending_on_me") or {}
        is_pending = bool(pend.get("is_pending"))
        pend_label = f"Yes ({pend.get('priority', 'low')})" if is_pending else "No"
        deep_url = f"{dashboard_url}#project={p['id']}"
        status_label = p["status_label"]
        if p.get("progress") is not None:
            status_label = f"{status_label} ({p['progress']}%)"
        status_bg = STATUS_CELL_COLORS.get(p["status"], "#f1f3f4")

        table_data.append(
            [
                p["name"],
                status_label,
                pend_label,
                str(p.get("updated_date") or str(p.get("updated_at") or "")[:10]),
                p["summary"],
            ]
        )
        table_cell_colors.append(["", status_bg, "#fff2cc" if is_pending else "", "", ""])
        table_cell_bold.append([True, False, is_pending, False, False])
        table_cell_urls.append([deep_url, "", "", "", ""])

    ops.append(
        {
            "op": "insert-table",
            "table_data": table_data,
            "table_header_bg_color": TABLE_HEADER_BG,
            "table_header_text_color": HEADING_COLOR,
            "table_header_bold": True,
            "table_font_family": "Roboto",
            "table_font_size": 9,
            "table_cell_colors": table_cell_colors,
            "table_cell_bold": table_cell_bold,
            "table_cell_urls": table_cell_urls,
            "table_col_widths": [135, 92, 92, 82, 260],
            "table_border_color": TABLE_BORDER,
            "table_border_width": 0.5,
        }
    )

    ops.append(
        {
            "op": "rich-text",
            "font_size": 9,
            "runs": [
                normal_run("Status Key:  ", bold=True, font_size=9, text_color=MUTED_COLOR),
                normal_run("Yellow", bold=True, font_size=9, text_color="#b45309"),
                normal_run(" = Pending on Me   ", font_size=9, text_color=MUTED_COLOR),
                normal_run("Green", bold=True, font_size=9, text_color="#137333"),
                normal_run(" = Active / Done   ", font_size=9, text_color=MUTED_COLOR),
                normal_run("Red", bold=True, font_size=9, text_color="#d93025"),
                normal_run(" = Blocked   ", font_size=9, text_color=MUTED_COLOR),
                normal_run("Gray", bold=True, font_size=9, text_color=MUTED_COLOR),
                normal_run(" = Paused", font_size=9, text_color=MUTED_COLOR),
            ],
        }
    )

    # Section 3: Brief Project Histories
    ops.extend(
        [
            {
                "op": "heading",
                "text": "3. Brief Project Histories",
                "level": "2",
                "font_family": "Roboto",
                "font_size": 18,
                "bold": True,
                "text_color": HEADING_COLOR,
                "space_above": 18,
                "space_below": 6,
            },
            {
                "op": "append",
                "text": (
                    "Recent dated milestones are listed below for each project so Gemini can answer "
                    "follow-up questions about what changed last and where to resume."
                ),
                "font_family": "Roboto",
                "font_size": 11,
                "text_color": BODY_COLOR,
            },
        ]
    )

    for p in projects:
        ops.append(
            {
                "op": "heading",
                "text": f"{p['name']} ({p['status_label']})",
                "level": "3",
                "font_family": "Roboto",
                "font_size": 13,
                "bold": True,
                "text_color": "#3c4043",
                "space_above": 12,
                "space_below": 3,
            }
        )
        intro_runs: list[dict[str, Any]] = [normal_run(p["summary"], text_color=BODY_COLOR)]
        links = p.get("links") or []
        if links:
            intro_runs.append(normal_run(" Links: ", text_color=MUTED_COLOR))
            for idx, lk in enumerate(links):
                if idx > 0:
                    intro_runs.append(normal_run(" · ", text_color=MUTED_COLOR))
                intro_runs.append(normal_run(lk["label"], text_color=LINK_COLOR, url=lk["url"]))
        ops.append({"op": "rich-text", "runs": intro_runs})

        for entry in (p.get("history") or [])[:5]:
            ops.append(
                {
                    "op": "rich-text",
                    "bullet_preset": "BULLET_DISC_CIRCLE_SQUARE",
                    "runs": [
                        normal_run(f"{entry['date']} — {entry['title']}: ", bold=True, text_color=BODY_COLOR),
                        normal_run(str(entry.get("note") or ""), text_color=BODY_COLOR),
                    ],
                }
            )

    # Footer
    ops.extend(
        [
            {"op": "horizontal-rule"},
            {
                "op": "append",
                "text": (
                    "Synced automatically from Antigravity Project Dashboard  •  "
                    "Say “update the project dashboard” in any Antigravity chat to refresh."
                ),
                "alignment": "CENTER",
                "font_family": "Roboto",
                "font_size": 8,
                "italic": True,
                "text_color": FOOTER_COLOR,
            },
        ]
    )

    return ops


def find_doc_id_by_title(title: str) -> str:
    proc = subprocess.run(
        ["gdrive", "readonly", "search", "--name-exact", title, "--json"],
        check=True,
        capture_output=True,
        text=True,
    )
    items = json.loads(proc.stdout or "[]")
    if not items:
        raise RuntimeError(f"No Google Drive file found with exact title: {title!r}")
    # Prefer Google Docs MIME type if multiple matches exist
    for item in items:
        if item.get("mimeType") == "application/vnd.google-apps.document":
            return str(item["id"])
    return str(items[0]["id"])


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync dashboard manifest to Google Docs.")
    parser.add_argument("--doc-id", help="Target Google Doc ID (kept out of git)")
    parser.add_argument("--find-by-title", action="store_true", help=f"Locate doc named {DEFAULT_DOC_TITLE!r} via gdrive")
    parser.add_argument("--title", default=DEFAULT_DOC_TITLE, help="Title to search when using --find-by-title")
    parser.add_argument("--manifest", type=Path, default=MANIFEST_PATH, help="Path to data/manifest.json")
    parser.add_argument("--dry-run", type=Path, help="Write generated batch JSON to this file without calling gdocs")
    args = parser.parse_args()

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    ops = build_batch_ops(manifest)

    if args.dry_run:
        args.dry_run.write_text(json.dumps(ops, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {len(ops)} batch ops to {args.dry_run}")
        return

    doc_id = args.doc_id
    if not doc_id and args.find_by_title:
        doc_id = find_doc_id_by_title(args.title)
    if not doc_id:
        parser.error("Provide --doc-id <DOCUMENT_ID> or --find-by-title.")

    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp:
        json.dump(ops, tmp, indent=2)
        tmp_path = Path(tmp.name)

    try:
        subprocess.run(
            ["gdocs", "mutate", "batch", doc_id, "--replace-all", "-f", str(tmp_path)],
            check=True,
        )
        print("Synced Google Doc successfully.")
    finally:
        tmp_path.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
