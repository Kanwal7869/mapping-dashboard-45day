#!/usr/bin/env python3
"""Generate data.json for the 45-day mapping dashboard from CSV inputs."""
from __future__ import annotations

import csv
import json
import re
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INPUT = ROOT / "dashboard-input"
OUT = ROOT / "data.json"

TODAY = datetime(2026, 11, 30)

PHASES = ["Week 1", "Week 2", "Weeks 3-4", "Weeks 5-6", "Later"]

WEEK1_DJ = {
    "DJ33", "DJ02", "DJ04", "DJ03", "DJ41", "DJ42", "DJ43", "DJ50", "DJ01", "DJ44",
}
WEEK2_DJ = {
    "DJ35", "DJ14", "DJ08", "DJ26", "DJ27", "DJ28", "DJ49",
    "DJ19", "DJ34", "DJ20", "DJ23", "DJ46",
}
WEEKS34_DJ = {"DJ36", "DJ37", "DJ47", "DJ24", "DJ25", "DJ10", "DJ11", "DJ12", "DJ13"}

LIMO_CORE_P1_MONEY_URLS = {
    "/abu-dhabi-airport-transfer/",
    "/services/graduation-limo-dubai/",
    "/services/birthday-limo-dubai/",
    "/dubai-to-abu-dhabi-chauffeur/",
    "/1-hour-limo-ride-dubai/",
    "/stretch-limo-dubai/",
    "/hummer-limo-dubai/",
    "/suv-limo-dubai/",
}

LIMO_WEEK2_OUTER_SLUGS = {
    "/christmas-in-dubai-limo/",
    "/nye-dubai-road-closures-transport/",
    "/celebrate-new-years-eve-in-dubai/",
}

MALA_WEEK1_STAGING = {
    "/corporate-yacht-charter-dubai/company-milestone/",
    "/corporate-yacht-charter-dubai/press-event/",
    "/corporate-yacht-charter-dubai/corporate-celebration/",
}
MALA_WEEK1_BIRTHDAY = {"/dubai-yacht-packages/birthday/"}

MALA_WEEK2_REVIEW_PREFIXES = (
    "/weekly-yacht-rental-cost-dubai/",
    "/why-yacht-rental-expensive-dubai/",
    "/is-a-yacht-wedding-right-for-you/",
    "/private-vs-shared-yacht-cost-dubai/",
)

MALA_WEEKS34_URLS = {
    "/abu-dhabi-yacht-dinner/",
    "/half-day-yacht-rental-dubai/",
    "/full-day-yacht-rental-dubai/",
    "/half-day-yacht-charter-abu-dhabi/",
    "/full-day-yacht-charter-abu-dhabi/",
    "/overnight-yacht-charter-dubai/",
    "/weekly-yacht-charter-dubai/",
    "/multi-day-yacht-charter-dubai/",
    "/minimum-yacht-rental-duration-dubai/",
}

MALA_WEEKS56_URLS = {
    "/yacht-types-dubai/",
    "/yacht-rental-capacity-dubai/",
    "/yacht-types-comparison/",
    "/small-vs-large-yacht/",
    "/rent-2-people-yacht-dubai/",
    "/rent-4-people-yacht-dubai/",
    "/rent-10-15-people-yacht-dubai/",
    "/rent-20-people-yacht-dubai/",
    "/rent-50-100-person-yacht-dubai/",
}


def norm_url(url: str) -> str:
    url = (url or "").strip()
    if not url or url in ("—", "-"):
        return ""
    if url.startswith("http"):
        try:
            from urllib.parse import urlparse

            p = urlparse(url)
            url = p.path or "/"
        except Exception:
            pass
    if not url.startswith("/"):
        url = "/" + url
    if not url.endswith("/") and "." not in url.split("/")[-1]:
        url += "/"
    return url


def parse_due(raw: str) -> str | None:
    raw = (raw or "").strip()
    if not raw:
        return None
    m = re.match(r"(\d{1,2})\s+(\w{3})(?:\s|$|(?:\s*-\s*\d))", raw)
    if not m:
        return None
    day, mon = int(m.group(1)), m.group(2).title()
    months = {
        "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
        "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12,
    }
    if mon not in months:
        return None
    year = 2026 if months[mon] >= 11 else 2027
    try:
        return datetime(year, months[mon], day).strftime("%Y-%m-%d")
    except ValueError:
        return None


def is_done_status(st: str) -> bool:
    s = (st or "").strip()
    return s in ("Live", "Draft")


def work_type_for_url(url: str, staging: str = "") -> str:
    if norm_url(url) or (staging or "").strip():
        return "Content"
    return "Section (no URL)"


def parse_blocks_job_ids(raw: str) -> list[str]:
    if not raw:
        return []
    return sorted(set(re.findall(r"DJ\d+", raw.upper(), re.I)))


def link_questions_to_items(questions: list[dict], items: list[dict]) -> None:
    by_job: dict[str, dict] = {}
    for r in items:
        jid = (r.get("rowJobId") or "").strip().upper()
        if re.fullmatch(r"DJ\d+", jid):
            by_job[jid] = r
    for q in questions:
        ids = parse_blocks_job_ids(q.get("blocksJobs", ""))
        linked = []
        for jid in ids:
            if jid in by_job:
                row = by_job[jid]
                linked.append({
                    "rowJobId": jid,
                    "title": row.get("title", ""),
                    "status": row.get("status", ""),
                    "phase": row.get("phase", ""),
                })
        q["linkedItems"] = linked


def map_dj_work_type(typ: str, action: str) -> str:
    t = (typ or "").lower()
    if t in ("publish",) and "writer" in (action or "").lower():
        return "Content"
    if t in ("remove", "links", "template", "data", "schema", "audit", "qa", "menu", "indexing", "other"):
        return "Technical"
    if "waiting on" in (action or "").lower() or "blocked" in (action or "").lower():
        return "Decision"
    return "Technical"


def map_dj_dashboard_status(st: str) -> str:
    s = (st or "").strip().lower()
    if not s:
        return "Remaining"
    if s == "live":
        return "Live"
    if "waiting on copy" in s:
        return "Draft"
    if "blocked" in s:
        return "Blocked"
    if "cancelled" in s or "merged" in s or "not needed" in s:
        return "On hold"
    if "waiting on decision" in s:
        return "Awaiting approval"
    if s in ("to do", "todo"):
        return "Remaining"
    return "Remaining"


def norm_priority(p: str) -> str:
    p = (p or "").strip()
    if not p:
        return ""
    if p.upper().startswith("P0"):
        return "P0"
    m = re.match(r"P([0-3])", p, re.I)
    return f"P{m.group(1)}" if m else p


def read_csv_rows(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8-sig", newline="")
    return list(csv.DictReader(text.splitlines()))


def limo_publication_status(st: str) -> str:
    s = (st or "").strip().lower()
    if "live" in s:
        return "Live"
    if "planned" in s or "blocked" in s:
        return "Remaining"
    if "draft" in s:
        return "Draft"
    return "Remaining"


def mala_status_col(row: dict) -> str:
    for k in row:
        if k.strip().lower() == "status" or k.startswith("Status"):
            val = row.get(k, "")
            if val and k != "Parent":
                return str(val)
    return ""


def phase_for_row(row: dict) -> str:
    site = row.get("site", "")
    tab = row.get("tab", "")
    job = row.get("rowJobId", "")
    url = norm_url(row.get("url", ""))
    pr = row.get("priority", "")
    slug = url

    if tab == "Developer Jobs" and job:
        jid = job.upper()
        if jid in WEEK1_DJ:
            return "Week 1"
        if jid in WEEK2_DJ:
            return "Week 2"
        if jid in WEEKS34_DJ:
            return "Weeks 3-4"
        return "Later"

    if site == "Mala Limousines (limousines.ae)":
        if slug in LIMO_CORE_P1_MONEY_URLS or slug == "/limo-rental-prices-dubai/":
            return "Weeks 3-4"
        if slug in LIMO_WEEK2_OUTER_SLUGS:
            return "Week 2"
        if tab == "Core Topical Map" and pr == "P2":
            return "Weeks 5-6"
        if tab == "Outer Topical Map" and pr == "P1":
            return "Weeks 5-6"
        if tab == "Outer Topical Map" and pr in ("P2", "P3"):
            return "Later"
        if tab == "Core Topical Map" and pr == "P1":
            pub = (row.get("status") or "").lower()
            if "seasonal" in (row.get("cluster") or "").lower() or "f1" in slug or "nye" in slug:
                if slug in ("/services/nye-chauffeur-service-dubai/", "/services/formula-1-chauffeur-service-abu-dhabi/"):
                    return "Week 1"
            if "live" in pub:
                return "Later"
            return "Later"
        return "Later"

    if site == "Mala Yacht Rental (malayachts.ae)":
        haystack = f"{slug} {row.get('stagingUrl', '')} {row.get('title', '')}".lower()
        if any(x in haystack for x in ("company-milestone", "press-event", "corporate-celebration")):
            return "Week 1"
        for u in MALA_WEEK1_STAGING:
            if u.strip("/") in haystack:
                return "Week 1"
        for u in MALA_WEEK1_BIRTHDAY:
            if u.strip("/") in haystack or "birthday-yacht-packages/birthday" in haystack:
                return "Week 1"
        if any(slug.startswith(norm_url(p)) or norm_url(p).strip("/") in slug for p in MALA_WEEK2_REVIEW_PREFIXES):
            return "Week 2"
        st = (row.get("status") or "").lower()
        if "on staging" in st and "awaiting" in st and tab == "Outer Topical Map":
            return "Week 2"
        for u in MALA_WEEKS34_URLS:
            if slug == norm_url(u) or u.strip("/") in slug:
                return "Weeks 3-4"
        if "dinner" in slug and "abu-dhabi" in slug:
            return "Weeks 3-4"
        if "duration" in (row.get("title") or "").lower() or "yacht-rental-by-duration" in (row.get("cluster") or "").lower():
            return "Weeks 3-4"
        for u in MALA_WEEKS56_URLS:
            if slug == norm_url(u) or u.strip("/") in slug:
                return "Weeks 5-6"
        if "yacht-type" in slug or "yacht-capacity" in slug or "yacht-types" in slug:
            return "Weeks 5-6"
        if tab == "Outer Topical Map" and not row.get("liveUrl"):
            return "Weeks 5-6"
        return "Later"

    return "Later"


def load_developer_jobs() -> list[dict]:
    rows = []
    path = INPUT / "limousines" / "Developer_Jobs.csv"
    for r in read_csv_rows(path):
        jid = (r.get("Job ID") or "").strip()
        if not jid.startswith("DJ"):
            rows.append({
                "site": "Mala Limousines (limousines.ae)",
                "tab": "Developer Jobs",
                "rowJobId": "",
                "title": jid[:300] if jid else "(empty row)",
                "url": "",
                "workType": "Section (no URL)",
                "cluster": "",
                "priority": "",
                "phase": "",
                "status": "Remaining",
                "owner": "",
                "dependsOn": "",
                "blockingQuestion": "",
                "protectedPage": False,
                "stagingUrl": "",
                "liveUrl": "",
                "liveApproval": "",
                "checks": "",
                "due": "",
                "lastUpdated": "",
                "notes": "",
            })
            continue
        st = map_dj_dashboard_status(r.get("Status", ""))
        rows.append({
            "site": "Mala Limousines (limousines.ae)",
            "tab": "Developer Jobs",
            "rowJobId": jid,
            "title": (r.get("Action") or r.get("From URL") or jid)[:200],
            "url": norm_url(r.get("From URL") or ""),
            "workType": map_dj_work_type(r.get("Type", ""), r.get("Owner", "")),
            "cluster": r.get("Type", ""),
            "priority": norm_priority(r.get("Priority", "")),
            "phase": "",
            "status": st,
            "owner": r.get("Owner", ""),
            "dependsOn": r.get("Depends on", ""),
            "blockingQuestion": r.get("Verify by", "") if "blocked" in (r.get("Status") or "").lower() else "",
            "protectedPage": "PROTECTED" in (r.get("Notes") or ""),
            "stagingUrl": "",
            "liveUrl": norm_url(r.get("From URL", "")) if st == "Live" else "",
            "liveApproval": "",
            "checks": "",
            "due": parse_due(r.get("Due", "")),
            "lastUpdated": "",
            "notes": r.get("Notes", ""),
        })
    return rows


def load_limo_core() -> list[dict]:
    rows = []
    path = INPUT / "limousines" / "Core_Topical_Map.csv"
    for r in read_csv_rows(path):
        child = (r.get("Child") or "").strip()
        parent = (r.get("Parent") or "").strip()
        title = child or parent or "(row)"
        pub = r.get("Status (publication)", r.get("Status (node type)", r.get("Status", "")))
        st = limo_publication_status(pub)
        url = norm_url(r.get("URL (optional)", ""))
        staging = (r.get("Staging URL") or "").strip()
        rows.append({
            "site": "Mala Limousines (limousines.ae)",
            "tab": "Core Topical Map",
            "rowJobId": (child or parent)[:40],
            "title": title,
            "url": url,
            "workType": work_type_for_url(url, staging),
            "cluster": r.get("Parent", ""),
            "priority": norm_priority(r.get("Priority", "")),
            "phase": "",
            "status": st,
            "owner": r.get("Owner", ""),
            "dependsOn": "",
            "blockingQuestion": "",
            "protectedPage": "PROTECTED" in (r.get("Notes / [CONFIRM] open", "") or ""),
            "stagingUrl": r.get("Staging URL", ""),
            "liveUrl": r.get("Live URL", ""),
            "liveApproval": "",
            "checks": "",
            "due": "",
            "lastUpdated": r.get("Last updated (Dubai)", ""),
            "notes": r.get("Notes / [CONFIRM] open", ""),
        })
    return rows


def load_limo_outer() -> list[dict]:
    rows = []
    path = INPUT / "limousines" / "Outer_Topical_Map.csv"
    for r in read_csv_rows(path):
        title = (r.get("Processed Title") or "").strip() or "(row)"
        live = (r.get("Live URL") or "").strip()
        st_raw = (r.get("Status") or "").strip().lower()
        if "live" in st_raw or live:
            st = "Live"
        elif "draft" in st_raw:
            st = "Draft"
        else:
            st = "Remaining"
        url = norm_url(r.get("URL (optional)", ""))
        staging = (r.get("Staging URL") or "").strip()
        rows.append({
            "site": "Mala Limousines (limousines.ae)",
            "tab": "Outer Topical Map",
            "rowJobId": title[:40],
            "title": title,
            "url": url,
            "workType": work_type_for_url(url, staging),
            "cluster": r.get("Cluster", ""),
            "priority": norm_priority(r.get("Priority", "")),
            "phase": "",
            "status": st,
            "owner": r.get("Owner", ""),
            "dependsOn": "",
            "blockingQuestion": "",
            "protectedPage": False,
            "stagingUrl": r.get("Staging URL", ""),
            "liveUrl": live,
            "liveApproval": "",
            "checks": "",
            "due": "",
            "lastUpdated": r.get("Last updated (Dubai)", ""),
            "notes": r.get("Notes / [CONFIRM] open", ""),
        })
    return rows


def load_mala_core() -> list[dict]:
    rows = []
    path = INPUT / "mala" / "Core_Topical_Map.csv"
    for r in read_csv_rows(path):
        child = (r.get("Child") or "").strip()
        parent = (r.get("Parent") or "").strip()
        title = (r.get("Processed H1 (optional)", "") or child or parent or "(row)").strip()
        url = norm_url(r.get("URL (optional)", ""))
        staging = (r.get("Staging URL") or "").strip()
        if not url and staging:
            url = norm_url(staging)
        status = mala_status_col(r)
        st_raw = status
        st = "Remaining"
        sl = st_raw.lower()
        if "live" in sl:
            st = "Live"
        elif "staging" in sl:
            st = "Staging"
        elif "draft" in sl:
            st = "Draft"
        elif "blocked" in sl:
            st = "Blocked"
        elif "brief ready" in sl:
            st = "Remaining"
        rows.append({
            "site": "Mala Yacht Rental (malayachts.ae)",
            "tab": "Core Topical Map",
            "rowJobId": (child or parent or title)[:40],
            "title": title,
            "url": url,
            "workType": work_type_for_url(r.get("URL (optional)", ""), staging),
            "cluster": r.get("Parent", ""),
            "priority": "",
            "phase": "",
            "status": st,
            "owner": r.get("Owner", ""),
            "dependsOn": "",
            "blockingQuestion": "",
            "protectedPage": False,
            "stagingUrl": r.get("Staging URL", ""),
            "liveUrl": r.get("Live URL", ""),
            "liveApproval": "",
            "checks": "",
            "due": "",
            "lastUpdated": r.get("Last updated (Dubai)", ""),
            "notes": r.get("Notes / [CONFIRM] open", ""),
        })
    return rows


def load_mala_outer() -> list[dict]:
    rows = []
    path = INPUT / "mala" / "Outer_Topical_Map.csv"
    for r in read_csv_rows(path):
        title = (r.get("Processed Title") or "").strip() or "(row)"
        st_raw = (r.get("Status") or "").strip()
        st = "Remaining"
        sl = st_raw.lower()
        if "live" in sl:
            st = "Live"
        elif "staging" in sl or "awaiting" in sl:
            st = "Staging"
        elif "draft" in sl:
            st = "Draft"
        url = norm_url(r.get("URL (optional)", ""))
        staging = (r.get("Staging URL") or "").strip()
        rows.append({
            "site": "Mala Yacht Rental (malayachts.ae)",
            "tab": "Outer Topical Map",
            "rowJobId": title[:40],
            "title": title,
            "url": url,
            "workType": work_type_for_url(url, staging),
            "cluster": "",
            "priority": "",
            "phase": "",
            "status": st,
            "owner": r.get("Owner", ""),
            "dependsOn": "",
            "blockingQuestion": "",
            "protectedPage": False,
            "stagingUrl": r.get("Staging URL", ""),
            "liveUrl": r.get("Live URL", ""),
            "liveApproval": "",
            "checks": "",
            "due": "",
            "lastUpdated": r.get("Last updated (Dubai)", ""),
            "notes": r.get("Notes / [CONFIRM] open", ""),
        })
    return rows


def load_questions() -> list[dict]:
    out = []
    for subdir, site_name in (
        ("limousines", "Mala Limousines (limousines.ae)"),
        ("mala", "Mala Yacht Rental (malayachts.ae)"),
    ):
        path = INPUT / subdir / "Questions_for_Syed.csv"
        for r in read_csv_rows(path):
            q = (r.get("Question") or "").strip()
            if not q or q.startswith("Rules"):
                continue
            st = (r.get("Status") or "Open").strip()
            out.append({
                "site": site_name,
                "date": r.get("Date", ""),
                "context": r.get("Blog / URL", ""),
                "question": q,
                "decisionTaken": r.get("Decision taken (safest option)", ""),
                "syedAnswer": r.get("Syed answer", ""),
                "status": st,
                "blocksJobs": r.get("Blocks jobs", ""),
            })
    return out


def build_summary(items: list[dict], questions: list[dict]) -> dict:
    open_q = [q for q in questions if (q.get("status") or "").lower() == "open"]
    blocked = [r for r in items if (r.get("status") or "") == "Blocked"]
    awaiting = [r for r in items if (r.get("status") or "") == "Awaiting approval"]
    overdue = []
    for r in items:
        d = r.get("due")
        if not d:
            continue
        try:
            if datetime.strptime(d, "%Y-%m-%d").date() < TODAY.date() and not is_done_status(r.get("status", "")):
                overdue.append(r)
        except ValueError:
            pass

    by_site_phase: dict = {}
    by_site_total: dict = {}
    for r in items:
        site = r["site"]
        phase = r.get("phase") or "Later"
        by_site_phase.setdefault(site, {}).setdefault(phase, {"done": 0, "remaining": 0, "total": 0})
        by_site_total.setdefault(site, {"done": 0, "remaining": 0, "total": 0})
        by_site_phase[site][phase]["total"] += 1
        by_site_total[site]["total"] += 1
        if is_done_status(r.get("status", "")):
            by_site_phase[site][phase]["done"] += 1
            by_site_total[site]["done"] += 1
        else:
            by_site_phase[site][phase]["remaining"] += 1
            by_site_total[site]["remaining"] += 1

    waiting_panel = [
        {
            "site": q["site"],
            "date": q.get("date", ""),
            "context": q.get("context", ""),
            "question": q.get("question", ""),
            "blocksJobs": q.get("blocksJobs", ""),
            "linkedItems": q.get("linkedItems", []),
        }
        for q in open_q
    ]

    plan_start = datetime(2026, 11, 30)
    day_of_45 = min(45, max(1, (TODAY.date() - plan_start.date()).days + 1))

    return {
        "generatedAt": TODAY.strftime("%Y-%m-%d"),
        "planStart": "2026-11-30",
        "planEnd": "2027-01-13",
        "dayOf45": day_of_45,
        "openQuestionsCount": len(open_q),
        "blockedCount": len(blocked),
        "awaitingCount": len(awaiting),
        "overdueCount": len(overdue),
        "bySitePhase": by_site_phase,
        "bySiteTotal": by_site_total,
        "waitingOnSyed": waiting_panel,
        "openQuestions": open_q,
        "blocked": [{"rowJobId": b.get("rowJobId"), "title": b.get("title"), "site": b.get("site")} for b in blocked],
        "overdue": [{"rowJobId": o.get("rowJobId"), "title": o.get("title"), "due": o.get("due"), "site": o.get("site")} for o in overdue],
    }


def main() -> None:
    items = []
    items.extend(load_developer_jobs())
    items.extend(load_limo_core())
    items.extend(load_limo_outer())
    items.extend(load_mala_core())
    items.extend(load_mala_outer())

    for r in items:
        r["phase"] = phase_for_row(r)

    questions = load_questions()
    link_questions_to_items(questions, items)
    payload = {
        "meta": {
            "title": "Kanwal 45-Day Topical Mapping Dashboard",
            "sites": [
                "Mala Limousines (limousines.ae)",
                "Mala Yacht Rental (malayachts.ae)",
            ],
            "phases": PHASES,
            "statusRule": "Live or Draft = done or in progress; all other statuses = remaining.",
        },
        "summary": build_summary(items, questions),
        "questions": questions,
        "rows": items,
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {len(items)} rows to {OUT}")


if __name__ == "__main__":
    main()