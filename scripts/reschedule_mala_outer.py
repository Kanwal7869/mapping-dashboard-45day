#!/usr/bin/env python3
"""Reschedule Mala Yacht outer topical map rows per Kanwal Dec 2 2026 rules."""
from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data.json"
CSV_PATH = ROOT / "dashboard-input" / "mala" / "Outer_Topical_Map.csv"

SITE = "Mala Yacht Rental (malayachts.ae)"
TAB = "Outer Topical Map"
PLAN_START = date(2026, 12, 2)
PLAN_END = date(2027, 1, 13)
DONE_STATUSES = {"Live", "Draft", "Staging"}

PHASE_RANGES = [
    ("Week 1", date(2026, 11, 30), date(2026, 12, 6)),
    ("Week 2", date(2026, 12, 7), date(2026, 12, 13)),
    ("Weeks 3-4", date(2026, 12, 14), date(2026, 12, 27)),
    ("Weeks 5-6", date(2026, 12, 28), date(2027, 1, 10)),
]

# Daily quality pick: most commercial core-intent (remaining topics first)
COMMERCIAL_DAILY_RANK = [
    "/minimum-yacht-rental-duration-dubai/",
    "/yacht-prices-by-type-dubai/",
    "/first-time-yacht-charter-dubai/",
    "/what-to-know-before-chartering-yacht/",
    "/how-to-book-yacht-abu-dhabi/",
    "/how-long-to-rent-a-yacht-dubai/",
    "/overnight-yacht-charter-guide/",
    "/yacht-types-dubai/",
    "/yacht-types-comparison/",
    "/motor-yacht-rental-dubai/",
    "/catamaran-rental-dubai/",
    "/sailing-yacht-rental-dubai/",
    "/how-to-book-yacht-dubai/",
    "/weekly-yacht-rental-cost-dubai/",
    "/private-vs-shared-yacht-cost-dubai/",
    "/yacht-rental-costs-inclusions-dubai/",
    "/what-affects-yacht-rental-prices-dubai/",
]

EXPLICIT_DUPLICATES = [
    (
        "/private-vs-shared-yacht-tours-dubai/",
        "Private vs Shared Yacht Tours in Dubai: Cost and Value",
    ),
    (
        "/weekly-yacht-charter-guide/",
        "How Much Does It Cost to Rent a Yacht for a Week?",
    ),
]


def load_quality_urls_from_csv() -> set[str]:
    urls: set[str] = set()
    with CSV_PATH.open(encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        next(reader, None)
        for row in reader:
            if len(row) < 3:
                continue
            url = (row[1] or "").strip()
            flag = (row[2] or "").strip()
            if url and flag == "Quality Node":
                if not url.startswith("/"):
                    url = "/" + url
                if not url.endswith("/"):
                    url += "/"
                urls.add(url)
    return urls


QUALITY_URLS = load_quality_urls_from_csv()


def norm_url(url: str) -> str:
    url = (url or "").strip()
    if not url:
        return ""
    if not url.startswith("/"):
        url = "/" + url
    if not url.endswith("/"):
        url += "/"
    return url


def phase_for_due(d: date) -> str:
    for name, start, end in PHASE_RANGES:
        if start <= d <= end:
            return name
    return "Later"


def is_topic_quality_node(row: dict) -> bool:
    notes = (row.get("notes") or "").lower()
    if "quality node" in notes:
        return True
    return norm_url(row.get("url") or "") in QUALITY_URLS


def commercial_rank(url: str) -> int:
    u = norm_url(url)
    try:
        return COMMERCIAL_DAILY_RANK.index(u)
    except ValueError:
        return 10_000


def seasonal_key(row: dict) -> tuple[int, str]:
    blob = " ".join(
        [row.get("title") or "", row.get("cluster") or "", row.get("url") or ""]
    ).lower()
    if "new year" in blob or "nye" in blob or "new years" in blob:
        b = 0
    elif "christmas" in blob:
        b = 1
    elif "winter" in blob:
        b = 2
    elif "birthday" in blob:
        b = 3
    elif "proposal" in blob or "engagement" in blob:
        b = 4
    else:
        b = 5
    return (b, row.get("title") or "")


def schedule_days() -> list[date]:
    days: list[date] = []
    d = PLAN_START
    while d <= PLAN_END:
        days.append(d)
        d += timedelta(days=1)
    return days


def pick_daily_quality(available: list[dict]) -> dict | None:
    """Most commercial core-intent still available (cost, booking, types, etc.)."""
    commercial = [
        r
        for r in available
        if commercial_rank(r.get("url") or "") < 10_000
    ]
    candidates = commercial or list(available)
    candidates.sort(
        key=lambda r: (commercial_rank(r.get("url") or ""), seasonal_key(r))
    )
    return candidates[0] if candidates else None


def recompute_summary(data: dict) -> None:
    phases = data["meta"]["phases"]
    DONE = {"Live", "Draft"}

    def bucket(st: str) -> str:
        return "done" if st in DONE else "remaining"

    by_site_phase: dict = defaultdict(
        lambda: defaultdict(lambda: {"done": 0, "remaining": 0, "total": 0})
    )
    by_site_total: dict = defaultdict(
        lambda: {"done": 0, "remaining": 0, "total": 0}
    )

    for r in data["rows"]:
        site = r["site"]
        ph = r["phase"]
        k = bucket(r["status"])
        by_site_phase[site][ph][k] += 1
        by_site_phase[site][ph]["total"] += 1
        by_site_total[site][k] += 1
        by_site_total[site]["total"] += 1

    summary = data["summary"]
    summary["generatedAt"] = "2026-12-02"
    summary["dayOf45"] = 3
    out_phase: dict = {}
    for site in data["meta"]["sites"]:
        out_phase[site] = {}
        for ph in phases:
            out_phase[site][ph] = dict(by_site_phase[site][ph])
    summary["bySitePhase"] = out_phase
    summary["bySiteTotal"] = {
        site: dict(by_site_total[site]) for site in data["meta"]["sites"]
    }


def run_schedule() -> dict:
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    yacht_outer_idx = [
        i
        for i, r in enumerate(data["rows"])
        if r["site"] == SITE and r["tab"] == TAB
    ]
    yacht_outer = [data["rows"][i] for i in yacht_outer_idx]

    duplicates: list[dict] = []
    available: list[dict] = []

    for r in yacht_outer:
        if r["status"] in DONE_STATUSES:
            r["qualityNode"] = is_topic_quality_node(r)
            continue
        if r["status"] != "Remaining":
            r["qualityNode"] = is_topic_quality_node(r)
            continue
        title = (r.get("title") or "").strip()
        if not title or title == "(row)" or (r.get("rowJobId") or "").strip() == "(row)":
            r["qualityNode"] = False
            r["due"] = ""
            r["phase"] = "Later"
            continue
        url = norm_url(r.get("url") or "")
        dup_title = None
        for dup_url, existing_title in EXPLICIT_DUPLICATES:
            if url == norm_url(dup_url):
                dup_title = existing_title
                break
        if dup_title:
            note = f"possible duplicate of {dup_title}"
            prev = (r.get("notes") or "") or ""
            if note not in prev:
                r["notes"] = f"{prev}; {note}".strip("; ").strip() if prev else note
            r["qualityNode"] = is_topic_quality_node(r)
            r["due"] = ""
            r["phase"] = "Later"
            duplicates.append(
                {"title": r["title"], "duplicate_of": dup_title, "url": url}
            )
            continue
        available.append(r)

    available.sort(key=seasonal_key)
    days = schedule_days()
    daily: dict[str, list[dict]] = {}
    pool = list(available)

    for i, day in enumerate(days):
        if not pool:
            daily[day.isoformat()] = []
            continue
        # 3 items on odd index days, 4 on even (1 QN + 2–3 others)
        target = 4 if i % 2 == 0 else 3
        day_rows: list[dict] = []

        q = pick_daily_quality(pool)
        if q:
            pool.remove(q)
            day_rows.append(q)

        need = target - len(day_rows)
        for _ in range(need):
            if not pool:
                break
            # NYE topics must land before 2026-12-31 when possible
            if day > date(2026, 12, 31):
                nye = [
                    x
                    for x in pool
                    if seasonal_key(x)[0] == 0
                ]
                if nye:
                    pick = nye[0]
                    pool.remove(pick)
                    day_rows.append(pick)
                    continue
            pick = pool.pop(0)
            day_rows.append(pick)

        due_str = day.isoformat()
        ph = phase_for_due(day)
        for row in day_rows:
            row["due"] = due_str
            row["phase"] = ph
            row["qualityNode"] = is_topic_quality_node(row)
        daily[due_str] = day_rows

    # Leftovers -> spread on last days or Later
    for row in pool:
        row["due"] = ""
        row["phase"] = "Later"
        row["qualityNode"] = is_topic_quality_node(row)

    # Ensure every yacht outer row has qualityNode
    for r in yacht_outer:
        if "qualityNode" not in r:
            r["qualityNode"] = is_topic_quality_node(r)

    recompute_summary(data)
    DATA_PATH.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    return {
        "daily": daily,
        "duplicates": duplicates,
        "leftover_count": len(pool),
        "scheduled": sum(len(v) for v in daily.values()),
    }


if __name__ == "__main__":
    result = run_schedule()
    print(json.dumps({k: v if k != "daily" else f"{len(v)} days" for k, v in result.items()}))