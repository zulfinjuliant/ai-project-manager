#!/usr/bin/env python3
"""Validate a project file. Exit 1 when there are errors, 0 when there are only warnings."""
import argparse
import json

from calculate_cpm import network, schedule, topological
from pm_common import ProjectError, baseline_digest, leaves, load, number, parse_date, run

CR_STATUS = ("Submitted", "Under Review", "Approved", "Rejected", "Deferred", "Implemented")
SINGLE_VALUE_FACTS = ("start_date", "end_date", "budget", "manager", "sponsor", "version")


def validate(data):
    out = []

    def add(level, code, message):
        out.append({"level": level, "code": code, "message": message})

    p = data["project"]
    for field in ("id", "name"):
        if not p.get(field):
            add("error", "missing-field", f"project.{field} is missing.")
    if not p.get("start_date"):
        add("error", "missing-start-date", "Project start date is missing.")
    dates = {}
    for field in ("start_date", "end_date", "status_date"):
        try:
            dates[field] = parse_date(p.get(field), f"project.{field}")
        except ProjectError as e:
            add("error", "invalid-date", str(e))
    if dates.get("start_date") and dates.get("end_date") and dates["end_date"] < dates["start_date"]:
        add("error", "conflicting-dates", "Project end date is before the start date.")

    # facts: traceability and cross-document conflicts
    seen = {}
    for f in data["facts"]:
        if f.get("origin") == "source" and not (f.get("source") or {}).get("document"):
            add("warning", "missing-source", f"Fact '{f.get('field')}' is marked source-confirmed but has no document reference.")
        if f.get("field") in SINGLE_VALUE_FACTS:
            seen.setdefault(f["field"], {})[str(f.get("value"))] = (f.get("source") or {}).get("document", "no source")
    for field, values in seen.items():
        if len(values) > 1:
            code = "conflicting-dates" if field.endswith("date") else "conflicting-facts"
            detail = "; ".join(f"{v} ({d})" for v, d in values.items())
            add("warning", code, f"Sources disagree on {field}: {detail}. Confirm which applies.")

    # unique ids
    for key in ("tasks", "resources", "risks", "assumptions", "issues", "dependencies", "change_requests", "vendors"):
        ids = set()
        for r in data[key]:
            rid = r.get("id")
            if not rid:
                add("error", "missing-id", f"A record in {key} has no id.")
            elif rid in ids:
                add("error", "duplicate-id", f"Duplicate ID {rid} in {key}.")
            ids.add(rid)

    task_ids = {t.get("id") for t in data["tasks"]}
    resource_ids = {r.get("id") for r in data["resources"]}
    names = {}
    for t in data["tasks"]:
        tid = t.get("id", "?")
        key = (t.get("parent"), str(t.get("name", "")).strip().lower())
        if key in names:
            add("warning", "duplicate-name", f"{tid} and {names[key]} have the same name under one parent.")
        names[key] = tid
        if t.get("parent") and t["parent"] not in task_ids:
            add("error", "orphan-task", f"{tid}: parent {t['parent']} does not exist.")
        if t.get("parent") and not str(tid).startswith(str(t["parent"]) + "."):
            add("warning", "wbs-numbering", f"{tid} does not extend its parent number {t['parent']}.")
    for t in leaves(data):
        tid = t.get("id", "?")
        if not t.get("owner"):
            add("warning", "missing-owner", f"{tid} has no responsible owner.")
        elif resource_ids and t["owner"] not in resource_ids:
            add("error", "unknown-owner", f"{tid}: owner {t['owner']} is not a listed resource.")
        pr = t.get("progress")
        if pr is not None and (not number(pr) or not 0 <= pr <= 100):
            add("error", "invalid-progress", f"{tid}: progress {pr!r} is outside 0-100.")
        elif pr == 100 and not t.get("actual_finish"):
            add("warning", "missing-actual", f"{tid} is 100% complete without an actual finish date.")
        for field in ("budget", "actual_cost"):
            v = t.get(field)
            if v is not None and (not number(v) or v < 0):
                add("error", "invalid-budget", f"{tid}: {field} must be a non-negative number.")
        if number(pr) and pr > 0 and t.get("budget") and t.get("actual_cost") is None:
            add("warning", "missing-actual-cost", f"{tid} has progress but no actual cost.")
        if t.get("actual_start") and t.get("actual_finish") and t["actual_finish"] < t["actual_start"]:
            add("error", "conflicting-dates", f"{tid}: actual finish is before actual start.")
        status_date = p.get("status_date")
        for field in ("actual_start", "actual_finish"):
            if status_date and t.get(field) and t[field] > status_date:
                add("error", "future-actual", f"{tid}: {field} {t[field]} is after the status date.")
        for a in t.get("assignments", []):
            if a.get("resource") not in resource_ids:
                add("error", "unknown-resource", f"{tid}: assigned resource {a.get('resource')} does not exist.")

    # network, schedule, milestone order
    plan = None
    try:
        tasks, succ = network(data)
        topological(tasks, succ)
        plan = schedule(data)
        for w in plan["warnings"]:
            add("warning", "schedule", w)
    except ProjectError as e:
        msg = str(e)
        code = ("circular-dependency" if "Circular" in msg else
                "invalid-dependency" if "predecessor" in msg or "dependency" in msg else "schedule")
        add("error", code, msg)
    if plan:
        previous = None
        for mid in data.get("milestone_sequence", []):
            m = plan["tasks"].get(mid)
            if not m:
                add("error", "milestone-sequence", f"Milestone {mid} in milestone_sequence does not exist.")
                continue
            if previous and m["finish"] < previous["finish"]:
                add("error", "milestone-sequence",
                    f"Milestone {mid} ({m['finish']}) falls before {previous['id']} ({previous['finish']}).")
            previous = m
        over = overallocations(data, plan)
        for rid, o in over.items():
            add("warning", "overallocation",
                f"{rid} peaks at {o['peak']:.0f}% against {o['capacity']:.0f}% capacity ({o['days']} days, first {o['first']}).")

    # budget
    budget = data.get("budget") or {}
    total = budget.get("total")
    spent = sum(t.get("budget") or 0 for t in leaves(data) if number(t.get("budget")))
    if total is not None:
        reserve = budget.get("contingency") or 0
        if not number(total) or total < 0 or not number(reserve) or reserve < 0:
            add("error", "invalid-budget", "budget.total and budget.contingency must be non-negative numbers.")
        elif spent and abs(spent + reserve - total) > 0.5:
            add("error", "invalid-budget",
                f"Task budgets ({spent:,.0f}) plus contingency ({reserve:,.0f}) do not equal budget.total ({total:,.0f}).")

    # RACI
    raci = data.get("raci") or {}
    if raci:
        for t in leaves(data):
            row = raci.get(t["id"], {})
            roles = "".join(row.values())
            if set(roles) - set("RACI"):
                add("error", "raci", f"{t['id']}: RACI values may only contain R, A, C, I.")
            if roles.count("A") != 1:
                add("warning", "raci", f"{t['id']} has {roles.count('A')} Accountable assignments (expected 1).")
            if "R" not in roles:
                add("warning", "raci", f"{t['id']} has no Responsible assignment.")
            if "C" not in roles and "I" not in roles:
                add("warning", "raci", f"{t['id']} has nobody Consulted or Informed.")

    # RAID
    scale = (p.get("risk_config") or {}).get("scale", 5)
    for r in data["risks"]:
        if not r.get("owner"):
            add("warning", "missing-risk-owner", f"Risk {r.get('id')} has no owner.")
        for field in ("probability", "impact"):
            if not number(r.get(field)) or not 1 <= r[field] <= scale:
                add("error", "invalid-risk", f"Risk {r.get('id')}: {field} must be 1-{scale}.")
    for key in ("issues", "dependencies", "assumptions"):
        for r in data[key]:
            if not r.get("owner"):
                add("warning", "missing-owner", f"{r.get('id')} in {key} has no owner.")

    # change control and baseline integrity
    approved = {}
    for c in data["change_requests"]:
        cid, status = c.get("id"), c.get("status")
        if status not in CR_STATUS:
            add("error", "change-status", f"{cid}: status {status!r} is not one of {', '.join(CR_STATUS)}.")
        if status in ("Approved", "Implemented"):
            if not c.get("approved_by") or not c.get("approved_on"):
                add("error", "unapproved-change", f"{cid} is {status} without approver and approval date.")
            else:
                approved[cid] = c
        elif c.get("applied_to_baseline") or c.get("implementation_status") in ("In Progress", "Done"):
            add("error", "unapproved-change", f"{cid} is being implemented but is only '{status}'.")
    base = data.get("baseline")
    if base:
        if not base.get("approved_by"):
            add("warning", "baseline", "Baseline is a draft: no approver recorded.")
        elif base.get("digest") != baseline_digest(base):
            add("error", "baseline", "Approved baseline was edited after approval. Restore it or re-approve it.")
        if base.get("change_request") and base["change_request"] not in approved:
            add("error", "unapproved-change", f"Baseline cites {base['change_request']}, which is not approved.")
    return out


def overallocations(data, plan):
    """Day-by-day load per resource from the planned schedule."""
    load_by = {}
    for t in leaves(data):
        s = plan["tasks"].get(t["id"])
        if not s:
            continue
        for a in t.get("assignments", []):
            for day in range(s["es"], s["ef"]):
                per = load_by.setdefault(a.get("resource"), {})
                per[day] = per.get(day, 0) + (a.get("allocation") or 0)
    from pm_common import Calendar
    cal = Calendar(data)
    out = {}
    for r in data["resources"]:
        capacity = r.get("capacity_pct", 100)
        over = {d: v for d, v in load_by.get(r.get("id"), {}).items() if v > capacity}
        if over:
            out[r["id"]] = {"peak": max(over.values()), "capacity": capacity, "days": len(over),
                            "first": cal.date(min(over)).isoformat()}
    return out


def readiness(data):
    """Planning completeness checklist. A coverage indicator, not an audit."""
    p, ts = data["project"], leaves(data)

    def every(field):
        return bool(ts) and all(t.get(field) not in (None, "", []) for t in ts)

    checks = [
        ("Objectives", bool(p.get("objectives")), 10), ("Scope", bool(p.get("scope")), 10),
        ("Out of scope", bool(p.get("out_of_scope")), 5), ("Start and end dates", bool(p.get("start_date") and p.get("end_date")), 10),
        ("Sponsor", bool(p.get("sponsor")), 5), ("Project manager", bool(p.get("manager")), 5),
        ("Budget", (data.get("budget") or {}).get("total") is not None, 10),
        ("Tasks with owners", every("owner"), 10), ("Task durations", bool(ts) and all(t.get("duration") is not None or t.get("type") == "milestone" for t in ts), 10),
        ("Dependencies", sum(1 for t in ts if not t.get("predecessors")) == 1, 10),
        ("Working calendar", bool((data.get("calendar") or {}).get("working_days")), 5),
        ("Acceptance criteria", every("acceptance_criteria"), 5), ("Risks recorded", bool(data["risks"]), 5)]
    score = round(100 * sum(w for _, ok, w in checks if ok) / sum(w for _, _, w in checks))
    return {"score": score, "missing": [n for n, ok, _ in checks if not ok],
            "note": "Completeness indicator only. It is not an independent project audit."}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("project")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    data = load(a.project)
    findings, ready = validate(data), readiness(data)
    errors = sum(f["level"] == "error" for f in findings)
    if a.json:
        print(json.dumps({"findings": findings, "readiness": ready}, indent=2))
    else:
        for f in findings:
            print(f"{f['level'].upper():8}{f['code']:22}{f['message']}")
        print(f"\n{errors} error(s), {len(findings) - errors} warning(s). Readiness {ready['score']}/100. {ready['note']}")
        if ready["missing"]:
            print("Missing: " + ", ".join(ready["missing"]))
    return 1 if errors else 0


if __name__ == "__main__":
    run(main)
