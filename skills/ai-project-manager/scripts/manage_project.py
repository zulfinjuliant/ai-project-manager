#!/usr/bin/env python3
"""Controlled updates to a project file. Every change is written to a new file and logged in audit_events."""
import argparse
import csv
from datetime import datetime, timezone

from calculate_cpm import schedule
from pm_common import ProjectError, baseline_digest, leaves, load, parse_date, run, save

TRANSITIONS = {"Submitted": ("Under Review", "Rejected", "Deferred"),
               "Under Review": ("Approved", "Rejected", "Deferred"),
               "Deferred": ("Under Review", "Rejected"), "Approved": ("Implemented",),
               "Rejected": (), "Implemented": ()}


def audit(data, actor, action, detail):
    data["audit_events"].append({"id": f"AUD-{len(data['audit_events']) + 1:04}",
                                 "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                 "by": actor, "action": action, "detail": detail})


def set_baseline(data, approved_by, change_request=None, draft=False):
    old = data.get("baseline")
    if old and old.get("approved_by"):
        cr = next((c for c in data["change_requests"] if c.get("id") == change_request), None)
        if not cr or cr.get("status") not in ("Approved", "Implemented"):
            raise ProjectError("An approved baseline exists. Re-baselining needs --change-request with an Approved change.")
    if not draft and not approved_by:
        raise ProjectError("--approved-by is required, or use --draft.")
    plan = schedule(data)
    if not plan["reliable"]:
        raise ProjectError("Cannot baseline: " + plan["warnings"][0])
    budgets = {t["id"]: t.get("budget") for t in leaves(data)}
    base = {"version": (old or {}).get("version", 0) + 1, "approved_by": None if draft else approved_by,
            "approved_on": None if draft else datetime.now().date().isoformat(),
            "change_request": change_request,
            "tasks": {i: {"start": t["start"], "finish": t["finish"], "budget": budgets[i]}
                      for i, t in plan["tasks"].items()}}
    base["digest"] = baseline_digest(base)
    if old:
        data.setdefault("baseline_history", []).append(old)
    data["baseline"] = base
    audit(data, approved_by or "draft", "baseline", f"Baseline v{base['version']} {'drafted' if draft else 'approved'}")


def change_status(data, cr_id, status, actor):
    cr = next((c for c in data["change_requests"] if c.get("id") == cr_id), None)
    if not cr:
        raise ProjectError(f"Change request {cr_id} not found.")
    if status not in TRANSITIONS.get(cr.get("status"), ()):
        raise ProjectError(f"{cr_id} cannot move from {cr.get('status')} to {status}.")
    if not actor:
        raise ProjectError("--by is required: name the person who made the decision.")
    cr.setdefault("history", []).append({"from": cr["status"], "to": status, "by": actor})
    if status == "Approved":
        cr["approved_by"], cr["approved_on"] = actor, datetime.now().date().isoformat()
    cr["status"] = status
    audit(data, actor, "change-status", f"{cr_id} -> {status}")


def progress(data, task_id, pct, actor, on, actual_cost=None):
    t = next((x for x in leaves(data) if x["id"] == task_id), None)
    if not t:
        raise ProjectError(f"Task {task_id} not found.")
    if not 0 <= pct <= 100:
        raise ProjectError("Progress must be between 0 and 100.")
    if not actor:
        raise ProjectError("--by is required.")
    parse_date(on, "--date")
    if actual_cost is not None and actual_cost < 0:
        raise ProjectError("Actual cost cannot be negative.")
    before = (t.get("progress"), t.get("actual_cost"))
    t["progress"] = pct
    if pct > 0:
        t.setdefault("actual_start", on)
        t["actual_start"] = t["actual_start"] or on
    if pct == 100:
        t["actual_finish"], t["status"] = on, "Completed"
    else:
        t["actual_finish"] = None
        t["status"] = "In Progress" if pct else "Not Started"
    if actual_cost is not None:
        t["actual_cost"] = actual_cost
    audit(data, actor, "progress", f"{task_id}: progress/cost {before} -> {(pct, t.get('actual_cost'))} on {on}")


def import_csv(path, project_id, name, start):
    """Build a project file from templates/wbs-template.csv columns."""
    tasks = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        for n, row in enumerate(csv.DictReader(f), 2):
            row = {k: (v or "").strip() for k, v in row.items() if k}
            if not row.get("id"):
                raise ProjectError(f"{path} row {n}: id is required.")
            preds = []
            for token in filter(None, row.get("predecessors", "").split(";")):
                parts = token.strip().split(":")  # id[:type[:lag]]
                try:
                    preds.append({"id": parts[0], "type": parts[1] if len(parts) > 1 else "FS",
                                  "lag": int(parts[2]) if len(parts) > 2 else 0})
                except ValueError:
                    raise ProjectError(f"{path} row {n}: bad predecessor '{token}'.")
            t = {k: row[k] for k in ("id", "name", "type", "parent", "description", "deliverable", "owner",
                                     "priority", "status", "acceptance_criteria") if row.get(k)}
            for k in ("duration", "budget"):
                if row.get(k):
                    try:
                        t[k] = float(row[k]) if k == "budget" else int(row[k])
                    except ValueError:
                        raise ProjectError(f"{path} row {n}: {k} '{row[k]}' is not a number.")
            t["predecessors"] = preds
            t["source"] = {"document": path, "locator": f"row {n}"}
            tasks.append(t)
    return {"schema_version": "1.0", "project": {"id": project_id, "name": name, "start_date": start},
            "calendar": {"working_days": [0, 1, 2, 3, 4], "holidays": []}, "tasks": tasks}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("baseline")
    b.add_argument("--approved-by")
    b.add_argument("--change-request")
    b.add_argument("--draft", action="store_true")
    c = sub.add_parser("change-status")
    c.add_argument("--id", required=True)
    c.add_argument("--status", required=True)
    c.add_argument("--by", required=True)
    g = sub.add_parser("progress")
    g.add_argument("--task", required=True)
    g.add_argument("--percent", type=float, required=True)
    g.add_argument("--date", required=True)
    g.add_argument("--actual-cost", type=float)
    g.add_argument("--by", required=True)
    for s in (b, c, g):
        s.add_argument("project")
        s.add_argument("--out", required=True)
    i = sub.add_parser("import-csv")
    i.add_argument("csv")
    i.add_argument("--id", required=True)
    i.add_argument("--name", required=True)
    i.add_argument("--start", required=True)
    i.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.cmd == "import-csv":
        save(a.out, import_csv(a.csv, a.id, a.name, a.start))
    else:
        data = load(a.project)
        if a.cmd == "baseline":
            set_baseline(data, a.approved_by, a.change_request, a.draft)
        elif a.cmd == "change-status":
            change_status(data, a.id, a.status, a.by)
        else:
            progress(data, a.task, a.percent, a.by, a.date, a.actual_cost)
        data["project"]["version"] = data["project"].get("version", 1) + 1
        save(a.out, data)
    print(f"Wrote {a.out}")


if __name__ == "__main__":
    run(main)
