import json
from collections import defaultdict
from pathlib import Path

d = json.loads(Path(__file__).resolve().parent.parent.joinpath("data.json").read_text(encoding="utf-8"))
DONE = {"Live", "Draft"}


def bucket(st):
    return "done" if st in DONE else "remaining"


print("=== Summary counts (all sheet rows) ===")
for site in d["meta"]["sites"]:
    print(f"\n{site}")
    by = defaultdict(lambda: {"done": 0, "remaining": 0, "total": 0})
    site_rows = [r for r in d["rows"] if r["site"] == site]
    for r in site_rows:
        ph = r["phase"]
        k = bucket(r["status"])
        by[ph][k] += 1
        by[ph]["total"] += 1
    for ph in d["meta"]["phases"]:
        x = by[ph]
        if x["total"]:
            print(
                f"  {ph}: {x['done']} done/in progress, {x['remaining']} remaining ({x['total']} total)"
            )
    t_done = sum(1 for r in site_rows if bucket(r["status"]) == "done")
    print(
        f"  ALL PHASES: {t_done} done/in progress, {len(site_rows) - t_done} remaining ({len(site_rows)} total)"
    )

s = d["summary"]
print(f"\nOpen Syed questions: {s['openQuestionsCount']}")
print(f"Blocked items: {s['blockedCount']}")
print(f"Overdue due dates: {s['overdueCount']}")