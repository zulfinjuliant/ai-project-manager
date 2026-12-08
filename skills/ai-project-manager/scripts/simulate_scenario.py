#!/usr/bin/env python3
"""What-if simulation on a copy of the project. The project file and baseline are never modified."""
import argparse
import copy
import json
from datetime import timedelta

from calculate_cpm import schedule
from calculate_evm import performance
from pm_common import Calendar, ProjectError, leaves, load, parse_date, run


def apply(data, scenario):
    cal = Calendar(data)
    sim = copy.deepcopy(data)
    tasks = {t["id"]: t for t in leaves(sim)}
    before = schedule(data, forecast=True)
    added_cost = 0
    for c in scenario.get("changes", []):
        t = tasks.get(c.get("task"))
        if not t:
            raise ProjectError(f"Scenario {scenario.get('id')}: task {c.get('task')!r} not found.")
        extra = c.get("add_working_days", 0)
        if c.get("add_calendar_days"):
            old = parse_date(before["tasks"][t["id"]]["finish"])
            new = old + timedelta(c["add_calendar_days"])
            end_after = cal.elapsed(new)
            extra += end_after - (cal.index(old) + 1)
        if extra:
            if t.get("actual_finish"):
                raise ProjectError(f"Task {t['id']} is already complete; model rework as a change to a later task.")
            if t.get("type") == "milestone":
                raise ProjectError(f"Task {t['id']} is a milestone; delay the task that feeds it.")
            current = before["tasks"][t["id"]]
            if t.get("actual_start"):
                status = parse_date(data["project"]["status_date"])
                left = current["ef"] - cal.elapsed(status)
                t["remaining_duration"] = left + extra
            else:
                t["duration"] = t.get("duration", 0) + extra
        added_cost += c.get("add_cost", 0)
    return sim, added_cost


def simulate(data, scenario):
    sim, added_cost = apply(data, scenario)
    before, after = schedule(data, forecast=True), schedule(sim, forecast=True)
    cal = Calendar(data)

    def slip(i):
        return cal.index(parse_date(after["tasks"][i]["finish"])) - cal.index(parse_date(before["tasks"][i]["finish"]))

    milestones = [{"id": i, "name": t["name"], "before": before["tasks"][i]["finish"], "after": t["finish"],
                   "slip_working_days": slip(i)} for i, t in after["tasks"].items() if t["type"] == "milestone"]
    affected = [i for i in after["order"] if slip(i)]
    owners = sorted({t.get("owner") for t in leaves(sim) if t["id"] in affected and t.get("owner")})
    result = {
        "id": scenario.get("id"), "name": scenario.get("name"), "label": "SIMULATION - not actual results",
        "assumptions": scenario.get("assumptions", []),
        "finish_before": before["finish"], "finish_after": after["finish"],
        "project_slip_working_days": after["duration_working_days"] - before["duration_working_days"],
        "end_date_breached": bool(data["project"].get("end_date")) and after["finish"] > data["project"]["end_date"],
        "milestones_moved": [m for m in milestones if m["slip_working_days"]],
        "end_date_breached_before": bool(data["project"].get("end_date")) and before["finish"] > data["project"]["end_date"],
        "affected_tasks": affected, "affected_owners": owners,
        "critical_path_after": after["critical_path"], "added_cost": added_cost,
        "resource_impact": scenario.get("resource_impact"), "risk_exposure": scenario.get("risk_exposure"),
        "actions": scenario.get("actions", []), "escalation": scenario.get("escalation")}
    try:
        perf = performance(data)
        if perf["EAC"] is not None:
            result["eac_before"] = perf["EAC"]
            result["eac_after"] = perf["EAC"] + added_cost
        pct = scenario.get("actual_cost_over_planned_pct")
        if pct is not None:
            ac = perf["PV"] * (1 + pct / 100)
            from calculate_evm import evm
            result["overrun"] = {m: evm(perf["BAC"], perf["PV"], perf["EV"], ac, m) for m in ("cpi", "atypical")}
            result["overrun_at_completion"] = {"EAC": perf["BAC"] * (1 + pct / 100), "VAC": -perf["BAC"] * pct / 100,
                                               "contingency": perf["contingency_reserve"]}
            result.pop("eac_after", None)
    except ProjectError as e:
        result["cost_warning"] = str(e)
    return result


def markdown(r, currency=""):
    def money(v):
        return "not available" if v is None else f"{currency} {v:,.0f}".strip()

    lines = [f"## Scenario {r['id']}: {r['name']}", "", f"**{r['label']}**", "",
             "**Assumptions:** " + "; ".join(r["assumptions"] or ["none stated"]), "",
             f"**Schedule impact:** forecast finish {r['finish_before']} to {r['finish_after']} "
             f"({r['project_slip_working_days']} working days added by this scenario). Project end date "
             f"{'already breached before this scenario' if r['end_date_breached_before'] else 'BREACHED' if r['end_date_breached'] else 'not breached'}.", "", "**Milestone impact:**"]
    lines += [f"- {m['id']} {m['name']}: {m['before']} to {m['after']} (+{m['slip_working_days']} wd)"
              for m in r["milestones_moved"]] or ["- No milestone moves."]
    lines += ["", f"**Cost impact:** added direct cost {money(r['added_cost'])} (assumed)."]
    if "eac_after" in r:
        lines.append(f"Forecast EAC {money(r['eac_before'])} to {money(r['eac_after'])}.")
    if "overrun" in r:
        o, c = r["overrun"], r["overrun_at_completion"]
        lines.append(f"Spend to date {money(o['cpi']['AC'])} against PV {money(o['cpi']['PV'])}. CPI {o['cpi']['CPI']:.2f}. "
                     f"EAC {money(o['atypical']['EAC'])} (one-off variance) to {money(o['cpi']['EAC'])} (trend continues). "
                     f"If the same percentage applies to the whole budget: EAC {money(c['EAC'])}, VAC {money(c['VAC'])}, "
                     f"contingency {money(c['contingency'])}.")
    lines += ["", f"**Resource impact:** {r['resource_impact'] or 'not assessed'} "
                  f"Owners of moved tasks: {', '.join(r['affected_owners']) or 'none'}.",
              "", f"**Risk exposure:** {r['risk_exposure'] or 'not assessed'}", "",
              "**Recommended corrective action (recommendations, not decisions):**"]
    lines += [f"- {a}" for a in r["actions"]]
    lines += ["", f"**Escalation:** {r['escalation'] or 'not assessed'}", ""]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("project")
    ap.add_argument("--scenario", help="id from the project's 'scenarios' list (default: all)")
    ap.add_argument("--delay", metavar="TASK:DAYS", help="ad hoc delay in calendar days, e.g. 3.3:14")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    data = load(a.project)
    if a.delay:
        task, sep, days = a.delay.partition(":")
        if not sep or not days.isdigit():
            raise ProjectError("--delay needs TASK:DAYS, for example 3.3:14")
        todo = [{"id": "adhoc", "name": f"{task} delayed {days} calendar days",
                 "changes": [{"task": task, "add_calendar_days": int(days)}]}]
    else:
        todo = [s for s in data.get("scenarios", []) if not a.scenario or s.get("id") == a.scenario]
    if not todo:
        raise ProjectError("No matching scenario.")
    results = [simulate(data, s) for s in todo]
    if a.json:
        print(json.dumps(results, indent=2))
    else:
        print("\n".join(markdown(r, data["project"].get("currency", "")) for r in results))


if __name__ == "__main__":
    run(main)
