#!/usr/bin/env python3
"""Portfolio dashboard (one or more project files) as a self-contained HTML page. No external libraries."""
import argparse
import html
import os
from collections import Counter
from datetime import date, timedelta

from analyze_risks import CLOSED, analyze, health
from calculate_evm import planned_fraction
from pm_common import Calendar, ProjectError, leaves, load, run

E = lambda x: html.escape(str(x))
TONE = {0: "#2e7d32", 1: "#b26a00", 2: "#c00000", 3: "#6b6b6b"}


def collect(data):
    planning = not data["project"].get("status_date")
    if planning:
        if any(t.get("progress") for t in leaves(data)):
            raise ProjectError(f"{data['project'].get('id')}: progress is recorded but project.status_date is missing.")
        start = date.fromisoformat(Calendar(data).start.isoformat())
        data = dict(data, project=dict(data["project"], status_date=(start - timedelta(1)).isoformat()))
    a = analyze(data)
    h = health(data, a)
    lv = leaves(data)
    done = all((t.get("progress") or 0) == 100 for t in lv)
    started = any(t.get("progress") for t in lv)
    delayed = bool(data["project"].get("end_date")) and a["forecast"]["finish"] > data["project"]["end_date"]
    state = "Completed" if done else "Delayed" if delayed else "At Risk" if h["level"] else "On Track" if started else "Not Started"
    if not started:
        h = {"label": "Gray - Not Started", "level": 3, "reasons": ["no progress recorded"]}
    return {"data": data, "a": a, "h": h, "state": state, "perf": a["performance"] or {}, "planning": planning}


def bar(label, value, maximum, color="#2f75b5", text=None):
    width = 0 if not maximum or value is None else min(100 * value / maximum, 100)
    shown = text if text is not None else ("not available" if value is None else f"{value:,.0f}")
    return (f'<div class="row"><span>{E(label)}</span><div class="track"><i style="width:{width:.1f}%;background:{color}"></i></div>'
            f'<b>{E(shown)}</b></div>')


def trend(data):
    """Planned (baseline) versus actual progress by week. Actual points come from recorded history only."""
    base = (data.get("baseline") or {}).get("tasks")
    if not base:
        return "<p>No baseline.</p>"
    cal = Calendar(data)
    first = date.fromisoformat(min(b["start"] for b in base.values()))
    last = date.fromisoformat(max(b["finish"] for b in base.values()))
    total = sum(b.get("budget") or 0 for b in base.values())
    if not total or last <= first:
        return "<p>No budget weights for a trend.</p>"
    x = lambda d: 30 + 360 * (d - first).days / (last - first).days
    y = lambda v: 130 - 1.2 * v
    day, planned = first, []
    while True:
        pct = 100 * sum((b.get("budget") or 0) * planned_fraction(date.fromisoformat(b["start"]), date.fromisoformat(b["finish"]), day, cal)
                        for b in base.values()) / total
        planned.append(f"{x(day):.1f},{y(pct):.1f}")
        if day >= last:
            break
        day = min(day + timedelta(7), last)
    actual = [(date.fromisoformat(s["date"]), s["actual_pct"]) for s in data.get("snapshots", [])]
    points = " ".join(f"{x(d):.1f},{y(v):.1f}" for d, v in actual if first <= d <= last)
    dots = "".join(f'<circle cx="{x(d):.1f}" cy="{y(v):.1f}" r="2.5" fill="#c00000"><title>{d}: {v}%</title></circle>' for d, v in actual)
    return (f'<svg viewBox="0 0 400 145" role="img" aria-label="Progress trend"><line x1="30" y1="130" x2="390" y2="130" stroke="#999"/>'
            f'<text x="0" y="14">100%</text><text x="8" y="132">0%</text><text x="30" y="143">{first}</text><text x="330" y="143">{last}</text>'
            f'<polyline points="{" ".join(planned)}" fill="none" stroke="#777" stroke-dasharray="4"/>'
            f'<polyline points="{points}" fill="none" stroke="#c00000" stroke-width="2"/>{dots}</svg>'
            f'<p>Dashed gray: planned. Solid red: actual from recorded snapshots{"" if actual else " (none recorded)"}.</p>')


def page(projects):
    items = [collect(d) for d in projects]
    currencies = {i["data"]["project"].get("currency", "") for i in items}
    cur = currencies.pop() if len(currencies) == 1 else None

    def total(key):
        values = [i["perf"].get(key) for i in items]
        return None if any(v is None for v in values) else sum(values)

    budgets = [(i["data"].get("budget") or {}).get("total") for i in items]
    budget = None if cur is None or None in budgets else sum(budgets)
    ac, bac, ev = (total(k) if cur is not None else None for k in ("AC", "BAC", "EV"))
    all_ev, all_bac = total("EV"), total("BAC")
    progress = 100 * all_ev / all_bac if cur is not None and all_bac else None
    states = Counter(i["state"] for i in items)
    money = lambda v: "not available" if v is None else f"{cur} {v:,.0f}"
    upcoming = sorted((m["forecast"], i["data"]["project"]["id"], m["id"], m["name"], m["slip_working_days"] or 0)
                      for i in items for m in i["a"]["milestones"] if not m["achieved"])
    soon = [m for i in items for m in upcoming if m[1] == i["data"]["project"]["id"]
            and m[0] <= (date.fromisoformat(i["a"]["status_date"]) + timedelta(21)).isoformat()]
    cards = [("Total Projects", len(items)), ("Active Projects", len(items) - states["Completed"] - states["Not Started"]),
             ("Completed Projects", states["Completed"]), ("Delayed Projects", states["Delayed"]),
             ("Projects at Risk", states["At Risk"]),
             ("Overall Progress (BAC-weighted)", "not available" if progress is None else f"{progress:.1f}%"),
             ("Total Budget", money(budget)), ("Actual Expenditure", money(ac)),
             ("Remaining Budget", money(None if budget is None or ac is None else budget - ac)),
             ("Open Issues", sum(x.get("status") not in CLOSED for i in items for x in i["data"]["issues"])),
             ("High and Critical Risks", sum(len(i["a"]["register"]["high_critical"]) for i in items)),
             ("Upcoming Milestones (21 days)", len(soon))]
    out = ['<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
           '<title>Project Dashboard</title><style>body{font:13px system-ui,sans-serif;margin:16px;background:#f4f6f9;color:#17202a}'
           '.grid{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(170px,1fr))}.wide{grid-template-columns:repeat(auto-fit,minmax(330px,1fr));margin-top:12px}'
           '.card{background:#fff;border:1px solid #dde2ea;border-radius:8px;padding:12px;overflow:auto}.card b.big{display:block;font-size:20px;margin-top:4px}'
           'h3{margin:0 0 8px;font-size:14px}.row{display:grid;grid-template-columns:110px 1fr 120px;gap:8px;align-items:center;margin:4px 0}'
           '.track{background:#e8ebf0;height:10px;border-radius:5px;overflow:hidden}.track i{display:block;height:100%}'
           'table{border-collapse:collapse;width:100%}td,th{border:1px solid #dde2ea;padding:4px;text-align:left}svg{width:100%}svg text{font-size:9px}'
           '.demo{background:#fff3c4;padding:8px;font-weight:700;margin-bottom:12px}</style><h1>Project Intelligence Dashboard</h1>']
    labels = sorted({i["data"]["project"].get("data_label") for i in items} - {None})
    out += [f'<div class="demo">{E(x)}</div>' for x in labels]
    out.append("<p>Data as of " + ", ".join(f"{E(i['data']['project']['id'])}: {'no status date (not started)' if i['planning'] else E(i['a']['status_date'])}" for i in items) + "</p>")
    out.append('<div class="grid">' + "".join(f'<div class="card">{E(k)}<b class="big">{E(v)}</b></div>' for k, v in cards) + '</div><div class="grid wide">')

    def card(title, body):
        out.append(f'<div class="card"><h3>{E(title)}</h3>{body}</div>')

    card("1. Project Health Overview", "".join(
        f'<p><b style="color:{TONE[i["h"]["level"]]}">{E(i["h"]["label"])}</b> {E(i["data"]["project"]["id"])}: {E("; ".join(i["h"]["reasons"]))}</p>' for i in items))
    body = ""
    for i in items:
        pr = i["perf"].get("progress", {})
        for lab, key, c in (("planned", "planned_pct", "#777"), ("actual", "actual_pct", "#2f75b5")):
            v = pr.get(key)
            body += bar(f"{i['data']['project']['id']} {lab}", v, 100, c, "not available" if v is None else f"{v:.1f}%")
    card("2. Planned vs Actual Progress", body)
    body = ""
    for i in items:
        e = i["perf"]
        u = None if e.get("AC") is None or not e.get("BAC") else 100 * e["AC"] / e["BAC"]
        body += bar(i["data"]["project"]["id"], u, 100, "#2f75b5", "not available" if u is None else f"{u:.1f}% of BAC")
    card("3. Budget Utilization", body)
    body = ""
    for i in items:
        for k in ("SPI", "CPI"):
            v = i["perf"].get(k)
            lab = "not available" if v is None else f"{v:.2f} " + ("On Track" if v >= .95 else "At Risk" if v >= .85 else "Critical")
            body += bar(f"{i['data']['project']['id']} {k}", v, 1.2, TONE[0 if v and v >= .95 else 1 if v and v >= .85 else 2], lab)
    card("4. Schedule Performance (SPI, with CPI)", body)
    body = ""
    for i in items:
        reg = i["a"]["register"]
        n = reg["scale"]
        cfg = i["data"]["project"].get("risk_config") or {}
        body += f'<p>{E(i["data"]["project"]["id"])}: rows = probability, columns = impact</p><table>'
        for p in reversed(range(n)):
            body += f"<tr><th>P{p + 1}</th>"
            for q in range(n):
                s = (p + 1) * (q + 1)
                tag, bg = (("Crit", "#f4b6b6") if s >= cfg.get("critical", 17) else ("High", "#ffd8a8") if s >= cfg.get("high", 10)
                           else ("Med", "#fff3c4") if s >= n else ("Low", "#d9efd9"))
                body += f'<td style="background:{bg}">{reg["heatmap"][p][q] or ""} <small>{tag}</small></td>'
            body += "</tr>"
        body += "<tr><th></th>" + "".join(f"<th>I{q + 1}</th>" for q in range(n)) + "</tr></table>"
    card("5. Risk Heatmap", body)
    card("6. Resource Utilization (average; peak shown if over capacity)", "".join(
        bar(r["name"], r["average_utilization_pct"], 100, "#c00000" if "Overallocated" in r["flags"] else "#2f75b5",
            f"{r['average_utilization_pct']}%" + (f" / {r['peak_pct']:.0f}% of {r['capacity_pct']}% Overallocated" if "Overallocated" in r["flags"] else ""))
        for i in items for r in i["a"]["resources"]))
    card("7. Milestone Timeline", "<table><tr><th>Date</th><th>Project</th><th>Milestone</th><th>Status</th></tr>" + "".join(
        f"<tr><td>{E(d)}</td><td>{E(p)}</td><td>{E(m)} {E(n)}</td><td>{f'Delayed +{s} wd' if s > 0 else 'On Track'}</td></tr>"
        for d, p, m, n, s in upcoming) + "</table>")
    card("8. Project Portfolio Status", "".join(bar(k, v, len(items), text=str(v)) for k, v in states.items()))
    tasks = Counter(t.get("status") or "Not Started" for i in items for t in leaves(i["data"]))
    card("9. Task Distribution", "".join(bar(k, v, sum(tasks.values())) for k, v in tasks.most_common()))
    card("10. Project Trend Analysis", "".join(f"<p>{E(i['data']['project']['id'])}</p>{trend(i['data'])}" for i in items))
    return "".join(out) + "</div></html>"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("projects", nargs="+")
    ap.add_argument("--out", default="out")
    a = ap.parse_args()
    data = [load(p) for p in a.projects]
    if len({d["project"].get("id") for d in data}) != len(data):
        raise ProjectError("Two project files share a project ID.")
    os.makedirs(a.out, exist_ok=True)
    p = data[0]["project"]
    name = p["id"] if len(data) == 1 else "PORTFOLIO"
    path = os.path.join(a.out, f"{name}_Dashboard_{p.get('status_date') or p.get('start_date')}_v{p.get('version', 1)}.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(page(data))
    print("Created", path)


if __name__ == "__main__":
    run(main)
