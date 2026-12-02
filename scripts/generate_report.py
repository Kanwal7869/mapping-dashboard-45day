#!/usr/bin/env python3
"""Build REPORT.md for Mala outer reschedule (run after reschedule_mala_outer.py)."""
from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from reschedule_mala_outer import (  # noqa: E402
    COMMERCIAL_DAILY_RANK,
    SITE,
    TAB,
    commercial_rank,
    is_topic_quality_node,
    norm_url,
    pick_daily_quality,
    schedule_days,
)

DATA_PATH = ROOT / "data.json"
REPORT_PATH = ROOT.parent / "REPORT.md"


def daily_quality_title(rows: list[dict]) -> str:
    """First scheduled item each day is the daily commercial quality pick."""
    if not rows:
        return ""
    available = rows  # already that day's set; first was chosen as QN
    return rows[0]["title"]


def main(commit_hash: str = "", push_ok: str = "pending") -> None:
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    def esc_cell(s: str) -> str:
        return (s or "").replace("|", "\\|")

    rows = [
        r
        for r in data["rows"]
        if r["site"] == SITE and r["tab"] == TAB and r.get("due")
    ]
    by_due: dict[str, list[dict]] = {}
    for r in rows:
        by_due.setdefault(r["due"], []).append(r)
    for due in by_due:
        by_due[due].sort(key=lambda x: x["title"])

    duplicates = [
        r
        for r in data["rows"]
        if r["site"] == SITE
        and r["tab"] == TAB
        and r["status"] == "Remaining"
        and "possible duplicate of" in (r.get("notes") or "")
    ]

    days = schedule_days()
    lines: list[str] = []
    lines.append("# Mala Yacht Rental — Outer Topical Map reschedule report")
    lines.append("")
    lines.append("Plan: daily from **2026-12-02** through **2027-01-13** (1 commercial quality pick + 2–3 seasonal/other topics per day).")
    lines.append("")

    for label, due in [("Today (2026-12-02)", "2026-12-02"), ("Tomorrow (2026-12-03)", "2026-12-03")]:
        lines.append(f"## {label}")
        lines.append("")
        day_rows = sorted(by_due.get(due, []), key=lambda r: (commercial_rank(r.get("url") or ""), r["title"]))
        # order by schedule: quality pick first (lowest commercial rank among day set)
        if day_rows:
            q = min(day_rows, key=lambda r: commercial_rank(r.get("url") or ""))
            others = [r for r in day_rows if r is not q]
            ordered = [q] + sorted(others, key=lambda r: r["title"])
        else:
            ordered = []
        for r in ordered:
            flag = "**daily quality pick**" if r is ordered[0] else ""
            qn = " (sheet quality node)" if r.get("qualityNode") else ""
            lines.append(f"- {r['title']}{qn} {flag}".rstrip())
        lines.append("")

    lines.append("## Day-by-day schedule")
    lines.append("")
    lines.append("| Date | Phase | Daily quality pick | Other topics |")
    lines.append("|------|-------|-------------------|--------------|")
    for day in days:
        due = day.isoformat()
        day_rows = by_due.get(due, [])
        if not day_rows:
            continue
        q = min(day_rows, key=lambda r: commercial_rank(r.get("url") or ""))
        others = [r["title"] for r in day_rows if r is not q]
        from reschedule_mala_outer import phase_for_due

        lines.append(
            f"| {due} | {phase_for_due(day)} | {esc_cell(q['title'])} | {esc_cell('; '.join(others))} |"
        )
    lines.append("")

    lines.append("## How daily quality picks were chosen")
    lines.append("")
    lines.append(
        "Each day, the first slot uses the highest-priority **commercial core-intent** URL still unscheduled, "
        "in this order (from Kanwal’s rules + `Outer_Topical_Map.csv` quality topics):"
    )
    lines.append("")
    for u in COMMERCIAL_DAILY_RANK:
        lines.append(f"- `{u}`")
    lines.append("")
    lines.append(
        "Sheet **Quality Node** URLs (column in `Outer_Topical_Map.csv`) set the boolean `qualityNode` on each row; "
        "the daily pick is separate and always prefers the commercial list above."
    )
    lines.append("")

    lines.append("## Possible duplicates (not scheduled)")
    lines.append("")
    if not duplicates:
        lines.append("None.")
    else:
        for r in duplicates:
            lines.append(f"- **{r['title']}** — {r.get('notes', '')}")
    lines.append("")

    lines.append("## Git")
    lines.append("")
    lines.append(f"- Commit: `{commit_hash or 'not yet committed'}`")
    lines.append(f"- Push: {push_ok}")
    lines.append("")

    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:])