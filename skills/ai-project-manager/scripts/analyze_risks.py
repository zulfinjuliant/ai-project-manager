#!/usr/bin/env python3
"""Risk scoring, heatmap, rule-based delay and cost warnings, resource and vendor checks.

Everything here is rule-based. No statistical prediction is made or implied.
"""
import argparse
import json
from datetime import timedelta

from calculate_cpm import schedule
from calculate_evm import performance, planned_fraction
from pm_common import Calendar, ProjectError, leaves, load, number, parse_date, run
from validate_project_data import overallocations

CLOSED = ("Closed", "Resolved", "Done", "Delivered", "Validated")


def risk_register(data):
    cfg = data["project"].get("risk_config") or {}
    scale = cfg.get("scale", 5)
    high, critical = cfg.get("high", 10), cfg.get("critical", 17)
    heat = [[0] * scale for _ in range(scale)]  # heat[probability-1][impact-1]
    scored, unscored = [], []
    for r in data["risks"]:
        p, i = r.get("probability"), r.get("impact")
        if not (number(p) and number(i) and 1 <= p <= scale and 1 <= i <= scale):
            unscored.append(r.get("id"))
            continue
        score = p * i
        rating = "Critical" if score >= critical else "High" if score >= high else "Medium" if score >= scale else "Low"
        scored.append(dict(r, score=score, rating=rating))
        if r.get("status") not in CLOSED:
            heat[int(p) - 1][int(i) - 1] += 1
    scored.sort(key=lambda r: (-r["score"], str(r.get("id"))))
    open_risks = [r for r in scored if r.get("status") not in CLOSED]
    return {"scale": scale, "heatmap": heat, "risks": scored, "top10": open_risks[:10], "unscored": unscored,
            "high_critical": [r for r in open_risks if r["rating"] in ("High", "Critical")]}


def resource_report(data, plan):
    over = overallocations(data, plan)
    horizon = max(plan["duration_working_days"], 1)
    rows = []
    for r in data["resources"]:
        pct_days = hours = actual = 0
        critical_owned, gaps = [], set()
        for t in leaves(data):
            for a in t.get("assignments", []):
                if a.get("resource") != r["id"]:
                    continue
                pct_days += (a.get("allocation") or 0) * plan["tasks"][t["id"]]["duration"]
                hours += a.get("planned_hours") or 0
                actual += a.get("actual_hours") or 0
            if t.get("owner") == r["id"]:
                if plan["tasks"][t["id"]]["critical"]:
                    critical_owned.append(t["id"])
                have = set()
                for a in t.get("assignments", []):
                    for x in data["resources"]:
                        if x["id"] == a.get("resource"):
                            have |= set(x.get("skills", []))
                gaps |= set(t.get("required_skills", [])) - have
        capacity = r.get("capacity_pct", 100)
        util = 100 * pct_days / (capacity * horizon) if capacity else None
        flags = []
        if r["id"] in over:
            flags.append("Overallocated")
        if util is not None and util < 30:
            flags.append("Underutilized")
        if gaps:
            flags.append("Skill gap: " + ", ".join(sorted(gaps)))
        if len(critical_owned) >= 3:
            flags.append(f"Dependency risk: owns {len(critical_owned)} critical tasks")
        rows.append({"id": r["id"], "name": r.get("name"), "role": r.get("role"), "department": r.get("department"),
                     "capacity_pct": capacity, "average_utilization_pct": None if util is None else round(util, 1),
                     "peak_pct": over.get(r["id"], {}).get("peak"), "planned_hours": hours, "actual_hours": actual,
                     "flags": flags})
    return rows


def analyze(data):
    cal = Calendar(data)
    status = parse_date(data["project"].get("status_date"), "project.status_date")
    if not status:
        raise ProjectError("project.status_date is required.")
    today = status.isoformat()
    plan = schedule(data)
    now = schedule(data, forecast=True)
    base = (data.get("baseline") or {}).get("tasks", {})
    warnings = []

    def warn(kind, item, severity, explanation, evidence, action):
        warnings.append({"basis": "Rule-based warning", "kind": kind, "item": item, "severity": severity,
                         "explanation": explanation, "evidence": evidence, "action": action})

    delayed, blocked, milestones = [], [], []
    for t in leaves(data):
        tid, f, b = t["id"], now["tasks"][t["id"]], base.get(t["id"])
        done = f["completed"]
        slip = None
        if b:
            slip = cal.index(parse_date(f["finish"])) - cal.index(parse_date(b["finish"]))
        if t.get("status") == "Blocked":
            blocked.append(tid)
        late = bool(b) and not done and (b["finish"] < today or slip > 0)
        if late:
            delayed.append({"id": tid, "name": t.get("name"), "baseline_finish": b["finish"],
                            "forecast_finish": f["finish"], "slip_working_days": slip, "float": f["total_float"]})
        if t.get("type") == "milestone":
            milestones.append({"id": tid, "name": t.get("name"), "baseline": b["finish"] if b else None,
                               "forecast": f["finish"], "slip_working_days": slip, "float": f["total_float"],
                               "achieved": done})
            if not done and slip and slip > 0:
                warn("Milestone at risk", tid, "High" if f["total_float"] <= 0 else "Medium",
                     f"{t.get('name')} is forecast {slip} working day(s) after baseline.",
                     f"Baseline {b['finish']}, forecast {f['finish']}, float {f['total_float']}.",
                     "Review predecessors and agree a recovery action.")
        elif b and not done:
            expected = 100 * planned_fraction(parse_date(b["start"]), parse_date(b["finish"]), status, cal)
            gap = expected - (t.get("progress") or 0)
            if gap >= 15:
                warn("Task likely to be delayed", tid, "High" if f["total_float"] <= 0 else "Medium",
                     f"{t.get('name')} is {gap:.0f} points behind planned progress.",
                     f"Planned {expected:.0f}%, actual {t.get('progress') or 0}%, float {f['total_float']}.",
                     "Confirm remaining duration with the owner; add resource or resequence.")
        if t.get("status") == "Blocked":
            warn("Blocked task", tid, "High", f"{t.get('name')} is blocked.",
                 t.get("blocker") or "No blocker recorded.", "Name an unblock owner and date.")

    for v in data["vendors"]:
        for d in v.get("deliveries", []):
            if d.get("actual"):
                continue
            expected = d.get("forecast") or d.get("due")
            if d.get("due") and (expected > d["due"] or d["due"] < today):
                warn("Vendor delivery risk", v["id"], "High",
                     f"{v.get('name')}: {d.get('item')} is late or forecast late.",
                     f"Due {d['due']}, forecast {d.get('forecast') or 'none'}.",
                     "Request a committed recovery date; check the contract SLA.")

    perf = None
    try:
        perf = performance(data)
        if perf["CPI"] is not None and perf["CPI"] < 0.95:
            warn("Budget overrun risk", "Project", "High" if perf["CPI"] < 0.9 else "Medium",
                 "Cost efficiency is below plan.",
                 f"CPI {perf['CPI']:.2f}, forecast EAC {perf['EAC']:,.0f} against BAC {perf['BAC']:,.0f}.",
                 "Review the largest cost variances and the contingency position.")
    except ProjectError as e:
        warn("Data gap", "Project", "Medium", "Cost performance not assessed.", str(e), "Supply the missing data.")

    resources = resource_report(data, plan)
    for r in resources:
        if "Overallocated" in r["flags"]:
            warn("Resource bottleneck", r["id"], "Medium", f"{r['name']} is overallocated.",
                 f"Peak {r['peak_pct']}% against capacity {r['capacity_pct']}%.", "Level the work or add capacity.")

    overdue = [i for i in data["issues"] if i.get("status") not in CLOSED and i.get("due_date") and i["due_date"] < today]
    horizon = (status + timedelta(14)).isoformat()
    critical_deps = [d for d in data["dependencies"] if d.get("status") not in CLOSED
                     and d.get("required_date") and d["required_date"] <= horizon]
    reg = risk_register(data)
    escalations = []
    for r in reg["risks"]:
        if r["rating"] == "Critical" and r.get("status") not in CLOSED:
            escalations.append(f"Critical risk {r['id']} (score {r['score']}): {r.get('description')}")
    for i in overdue:
        if i.get("severity") in ("High", "Critical"):
            escalations.append(f"Overdue {i['severity']} issue {i['id']}, due {i['due_date']}: {i.get('description')}")
    for m in milestones:
        if not m["achieved"] and (m["slip_working_days"] or 0) > 0 and m["float"] <= 0:
            escalations.append(f"Critical milestone {m['id']} forecast {m['forecast']} (baseline {m['baseline']}).")
    at_risk = sorted((m for m in milestones if not m["achieved"]),
                     key=lambda m: (-(m["slip_working_days"] or 0), m["float"], m["forecast"]))
    return {"status_date": today, "warnings": warnings, "delayed": delayed, "blocked": blocked,
            "milestones": milestones, "most_exposed_milestone": at_risk[0] if at_risk else None,
            "overdue_issues": overdue, "critical_dependencies": critical_deps, "escalations": escalations,
            "register": reg, "resources": resources, "performance": perf, "plan": plan, "forecast": now,
            "method_note": "Rule-based warnings from recorded data. Not a statistical prediction; "
                           "no accuracy has been validated against historical outcomes."}


def health(data, a):
    """Green / Amber / Red with the reasons, using configurable thresholds."""
    th = {"amber_index": 0.95, "red_index": 0.85, **(data["project"].get("health_thresholds") or {})}
    level, reasons = 0, []
    perf = a["performance"] or {}
    for name in ("CPI", "SPI"):
        v = perf.get(name)
        if v is None:
            level = max(level, 1)
            reasons.append(f"{name} unavailable")
        elif v < th["amber_index"]:
            level = max(level, 2 if v < th["red_index"] else 1)
            reasons.append(f"{name} {v:.2f}")
    target = data["project"].get("end_date")
    if target and a["forecast"]["finish"] > target:
        level = 2
        reasons.append(f"forecast finish {a['forecast']['finish']} after end date {target}")
    if a["escalations"]:
        level = max(level, 1)
        reasons.append(f"{len(a['escalations'])} escalation item(s)")
    label = ["Green - On Track", "Amber - At Risk", "Red - Critical or Delayed"][level]
    return {"label": label, "level": level, "reasons": reasons or ["no threshold breached"]}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("project")
    a = ap.parse_args()
    data = load(a.project)
    r = analyze(data)
    r["health"] = health(data, r)
    for k in ("plan", "forecast"):
        r.pop(k)
    print(json.dumps(r, indent=2))


if __name__ == "__main__":
    run(main)
