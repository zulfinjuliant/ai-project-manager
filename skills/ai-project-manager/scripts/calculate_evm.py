#!/usr/bin/env python3
"""Earned Value Management and weighted progress. Unavailable values are reported as null, never guessed."""
import argparse
import json

from pm_common import Calendar, ProjectError, leaves, load, number, parse_date, run


def ratio(a, b):
    return None if a is None or b is None or b == 0 else a / b


def diff(a, b):
    return None if a is None or b is None else a - b


def evm(bac, pv, ev, ac, method="cpi"):
    """Core formulas. Forecast methods:
    cpi: EAC = BAC / CPI (current cost efficiency continues)
    atypical: EAC = AC + (BAC - EV) (past variance will not recur)
    composite: EAC = AC + (BAC - EV) / (CPI * SPI)
    """
    for name, v in (("BAC", bac), ("PV", pv), ("EV", ev), ("AC", ac)):
        if v is not None and (not number(v) or v < 0):
            raise ProjectError(f"{name} must be a non-negative number, got {v!r}.")
    if method not in ("cpi", "atypical", "composite"):
        raise ProjectError(f"Unknown EAC method: {method}")
    cpi, spi = ratio(ev, ac), ratio(ev, pv)
    remaining = diff(bac, ev)
    if method == "cpi":
        eac = ratio(bac, cpi)
    elif method == "atypical":
        eac = None if ac is None or remaining is None else ac + remaining
    else:
        extra = ratio(remaining, None if cpi is None or spi is None else cpi * spi)
        eac = None if extra is None or ac is None else ac + extra
    warnings = []
    if ac is None:
        warnings.append("Actual Cost is missing: CV, CPI, EAC, ETC and VAC cannot be calculated.")
    elif ac == 0:
        warnings.append("Actual Cost is zero: CPI is undefined.")
    if pv == 0:
        warnings.append("Planned Value is zero: SPI is undefined.")
    if bac is None or bac == 0:
        warnings.append("Budget at Completion is missing or zero: percentages and forecasts are unreliable.")
    if ac and ev == 0:
        warnings.append("Earned Value is zero with spend recorded: a CPI-based forecast is undefined.")
    return {"BAC": bac, "PV": pv, "EV": ev, "AC": ac, "CV": diff(ev, ac), "SV": diff(ev, pv),
            "CPI": cpi, "SPI": spi, "EAC": eac, "ETC": diff(eac, ac), "VAC": diff(bac, eac),
            "eac_method": method, "warnings": warnings}


def planned_fraction(start, finish, status, cal):
    """Share of the baseline working days that have passed by the end of status date."""
    s, f = cal.index(start), cal.index(finish)
    now = cal.elapsed(status)
    if f < s:
        raise ProjectError(f"Baseline finish {finish} is before start {start}.")
    return min(max((now - s) / (f - s + 1), 0.0), 1.0)


def weight_of(task, basis):
    if basis == "budget":
        return task.get("budget") or 0
    if basis == "effort":
        return sum(a.get("planned_hours") or 0 for a in task.get("assignments", []))
    if basis == "weight":
        return task.get("weight") or 0
    raise ProjectError(f"Unknown progress weighting '{basis}'. Use budget, effort or weight.")


def performance(data, method="cpi"):
    """EVM and weighted progress from the approved baseline and recorded actuals."""
    cal = Calendar(data)
    status = parse_date(data["project"].get("status_date"), "project.status_date")
    if not status:
        raise ProjectError("project.status_date is required to measure performance.")
    base = (data.get("baseline") or {}).get("tasks")
    if not base:
        raise ProjectError("No baseline recorded. Set one with manage_project.py baseline before measuring PV.")
    basis = data["project"].get("progress_weighting", "budget")
    warnings, missing_ac, unbudgeted, unbaselined = [], [], [], []
    bac = pv = ev = ac = 0
    w_total = w_plan = w_actual = 0
    for t in leaves(data):
        tid = t.get("id")
        progress = t.get("progress") or 0
        if not number(progress) or not 0 <= progress <= 100:
            raise ProjectError(f"Task {tid}: progress must be between 0 and 100, got {progress!r}.")
        budget = t.get("budget")
        b = base.get(tid)
        if budget is None and t.get("type") != "milestone":
            unbudgeted.append(tid)
        if not b:
            unbaselined.append(tid)
        frac = planned_fraction(parse_date(b["start"]), parse_date(b["finish"]), status, cal) if b else 0
        value = (b or {}).get("budget", budget) or 0
        bac += value
        pv += value * frac
        ev += value * progress / 100
        if t.get("actual_cost") is not None:
            ac += t["actual_cost"]
        elif progress > 0 and value:
            missing_ac.append(tid)
        w = weight_of(t, basis)
        w_total += w
        w_plan += w * frac
        w_actual += w * progress / 100
    if missing_ac:
        warnings.append(f"Actual cost missing for started tasks: {', '.join(missing_ac)}.")
        ac = None
    if unbudgeted:
        warnings.append(f"No budget on: {', '.join(unbudgeted)}. They carry no earned value.")
    if unbaselined:
        warnings.append(f"Not in the baseline: {', '.join(unbaselined)}. Their planned value is zero.")
    result = evm(bac, pv, ev, ac, method)
    result["warnings"] = warnings + result["warnings"]
    result["progress"] = {"weighting": basis,
                          "planned_pct": None if not w_total else 100 * w_plan / w_total,
                          "actual_pct": None if not w_total else 100 * w_actual / w_total}
    if not w_total:
        result["warnings"].append(f"No '{basis}' weights recorded: overall progress is not calculated.")
    contingency = (data.get("budget") or {}).get("contingency")
    result["contingency_reserve"] = contingency
    result["remaining_budget"] = diff(bac, ac)
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("project", nargs="?")
    ap.add_argument("--method", default="cpi", choices=["cpi", "atypical", "composite"])
    for k in ("bac", "pv", "ev", "ac"):
        ap.add_argument(f"--{k}", type=float, help="direct input instead of a project file")
    a = ap.parse_args()
    if a.project:
        r = performance(load(a.project), a.method)
    else:
        r = evm(a.bac, a.pv, a.ev, a.ac, a.method)
    print(json.dumps(r, indent=2))


if __name__ == "__main__":
    run(main)
