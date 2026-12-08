#!/usr/bin/env python3
"""Critical Path Method with FS/SS/FF/SF links, lag/lead, calendars and a status-date forecast.

Offsets are working-day numbers. Finish offsets are exclusive: a 3-day task starting at 0 finishes at 3.
"""
import argparse
import json
import math

from pm_common import Calendar, ProjectError, leaves, load, number, parse_date, run

TYPES = ("FS", "SS", "FF", "SF")


def network(data):
    tasks = {}
    for t in leaves(data):
        tid = t.get("id")
        if not tid or tid in tasks:
            raise ProjectError(f"Task IDs must be present and unique (problem: {tid!r}).")
        d = 0 if t.get("type") == "milestone" else t.get("duration")
        if not number(d) or d < 0 or d != int(d):
            raise ProjectError(f"Task {tid}: duration must be a whole number of working days, got {d!r}.")
        tasks[tid] = dict(t, duration=int(d))
    if not tasks:
        raise ProjectError("No tasks to schedule.")
    succ = {i: [] for i in tasks}
    for tid, t in tasks.items():
        for p in t.get("predecessors", []):
            if p.get("id") not in tasks:
                raise ProjectError(f"Task {tid}: predecessor {p.get('id')!r} does not exist or is a summary row.")
            if p.get("type", "FS") not in TYPES:
                raise ProjectError(f"Task {tid}: dependency type {p.get('type')!r} is not one of {TYPES}.")
            if not number(p.get("lag", 0)) or p.get("lag", 0) != int(p.get("lag", 0)):
                raise ProjectError(f"Task {tid}: lag must be a whole number of working days.")
            succ[p["id"]].append((tid, p.get("type", "FS"), int(p.get("lag", 0))))
    return tasks, succ


def topological(tasks, succ):
    waiting = {i: len(t.get("predecessors", [])) for i, t in tasks.items()}
    ready = [i for i, n in waiting.items() if n == 0]
    order = []
    while ready:
        i = ready.pop(0)
        order.append(i)
        for s, _, _ in succ[i]:
            waiting[s] -= 1
            if waiting[s] == 0:
                ready.append(s)
    if len(order) != len(tasks):
        stuck = sorted(i for i, n in waiting.items() if n)
        raise ProjectError(f"Circular dependency involving: {', '.join(stuck)}")
    return order


def schedule(data, forecast=False):
    """Return {'reliable', 'warnings', 'finish', 'tasks': {id: dates and floats}, 'critical_path'}.

    forecast=False gives the plan from the network. forecast=True also applies actual dates and
    remaining work as of project.status_date.
    """
    cal = Calendar(data)
    tasks, succ = network(data)
    order = topological(tasks, succ)
    warnings = []

    starts = [i for i, t in tasks.items() if not t.get("predecessors")]
    ends = [i for i in tasks if not succ[i]]
    reliable = len(starts) == 1 and len(ends) == 1
    if not reliable:
        warnings.append(
            f"Dependency network is incomplete ({len(starts)} tasks without a predecessor: {', '.join(starts[:6])}; "
            f"{len(ends)} without a successor: {', '.join(ends[:6])}). Dates are provisional and "
            "no critical path is reported.")

    status = None
    if forecast:
        sd = parse_date(data["project"].get("status_date"), "project.status_date")
        if not sd:
            raise ProjectError("project.status_date is required for a forecast.")
        status = cal.elapsed(sd)  # first day with no actuals

    es, ef, fixed = {}, {}, set()
    for i in order:
        t = tasks[i]
        dur = t["duration"]
        low = 0
        for p in t.get("predecessors", []):
            kind, lag, j = p.get("type", "FS"), int(p.get("lag", 0)), p["id"]
            low = max(low, {"FS": ef[j] + lag, "SS": es[j] + lag,
                            "FF": ef[j] + lag - dur, "SF": es[j] + lag - dur}[kind])
        if t.get("start_no_earlier"):
            low = max(low, cal.index(parse_date(t["start_no_earlier"], f"task {i} start_no_earlier")))
        es[i], ef[i] = low, low + dur

        if not forecast:
            continue
        a_start = parse_date(t.get("actual_start"), f"task {i} actual_start")
        a_finish = parse_date(t.get("actual_finish"), f"task {i} actual_finish")
        progress = t.get("progress") or 0
        if a_finish:
            done = cal.elapsed(a_finish)
            es[i] = cal.index(a_start or a_finish) if dur else done
            ef[i] = done
            fixed.add(i)
        elif a_start:
            es[i] = cal.index(a_start)
            remaining = t.get("remaining_duration")
            if remaining is None:
                remaining = math.ceil(dur * (1 - progress / 100) - 1e-9)
            ef[i] = max(status, low) + remaining
        else:
            es[i] = max(low, status)
            ef[i] = es[i] + dur

    finish = max(ef.values())
    ls, lf = {}, {}
    for i in reversed(order):
        span = ef[i] - es[i]
        late = finish
        for s, kind, lag in succ[i]:
            late = min(late, {"FS": ls[s] - lag, "SS": ls[s] - lag + span,
                              "FF": lf[s] - lag, "SF": lf[s] - lag + span}[kind])
        lf[i], ls[i] = late, late - span

    def day(offset, is_finish, dur):
        if dur == 0:  # a milestone falls at the end of the preceding working day
            return cal.date(max(offset - 1, 0)).isoformat()
        return cal.date(max(offset - 1 if is_finish else offset, 0)).isoformat()

    out = {}
    for i in tasks:
        t, span = tasks[i], ef[i] - es[i]
        total = ls[i] - es[i]
        if i in fixed:
            start, end = t.get("actual_start") or t["actual_finish"], t["actual_finish"]
        else:
            start, end = day(es[i], False, span), day(ef[i], True, span)
        out[i] = {"id": i, "name": t.get("name", i), "type": t.get("type", "task"), "duration": t["duration"],
                  "es": es[i], "ef": ef[i], "ls": ls[i], "lf": lf[i], "total_float": total,
                  "start": start, "finish": end,
                  "late_start": day(ls[i], False, span), "late_finish": day(lf[i], True, span),
                  "completed": i in fixed,
                  "critical": reliable and i not in fixed and total <= 0}

    end_date = max(v["finish"] for v in out.values())
    target = parse_date(data["project"].get("end_date"), "project.end_date")
    if target and end_date > target.isoformat():
        warnings.append(f"Scheduled finish {end_date} is later than the project end date {target}.")
    return {"reliable": reliable, "warnings": warnings, "finish": end_date, "duration_working_days": finish,
            "tasks": out, "order": order,
            "critical_path": [i for i in order if out[i]["critical"]],
            "basis": "forecast at status date" if forecast else "network plan"}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("project")
    ap.add_argument("--forecast", action="store_true", help="apply actuals as of status_date")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    r = schedule(load(a.project), a.forecast)
    if a.json:
        print(json.dumps(r, indent=2))
        return
    for w in r["warnings"]:
        print("WARNING:", w)
    print(f"Basis: {r['basis']} | finish {r['finish']}")
    print(f"{'ID':10}{'ES':>4}{'EF':>4}{'LS':>4}{'LF':>4}{'TF':>4}  {'Start':11}{'Finish':11}Name")
    for i in r["order"]:
        t = r["tasks"][i]
        mark = " [CRITICAL]" if t["critical"] else " [DONE]" if t["completed"] else ""
        print(f"{i:10}{t['es']:>4}{t['ef']:>4}{t['ls']:>4}{t['lf']:>4}{t['total_float']:>4}  "
              f"{t['start']:11}{t['finish']:11}{t['name']}{mark}")


if __name__ == "__main__":
    run(main)
