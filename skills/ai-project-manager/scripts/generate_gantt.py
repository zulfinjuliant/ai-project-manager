#!/usr/bin/env python3
"""Gantt outputs: CSV data, interactive HTML (no external libraries) and Excel (needs openpyxl)."""
import argparse
import html
import json
import os
from datetime import date, timedelta

from calculate_cpm import schedule
from pm_common import ProjectError, load, run, safe_cell, write_csv

FIELDS = ["id", "level", "name", "type", "owner", "start", "finish", "duration", "baseline_start", "baseline_finish",
          "variance_days", "progress", "predecessors", "total_float", "status_flag"]


def rows(data):
    """One row per WBS item. Dates are the status-date forecast when available, else the plan."""
    plan = schedule(data, forecast=bool(data["project"].get("status_date")))
    base = (data.get("baseline") or {}).get("tasks", {})
    status = data["project"].get("status_date")
    out = []
    for t in sorted(data["tasks"], key=lambda t: [int(x) if x.isdigit() else 0 for x in str(t["id"]).split(".")]):
        tid = t["id"]
        if t.get("type") == "summary":
            kids = [k for k in plan["tasks"] if k.startswith(tid + ".")]
            if not kids:
                continue
            s = min(plan["tasks"][k]["start"] for k in kids)
            f = max(plan["tasks"][k]["finish"] for k in kids)
            bk = [base[k] for k in kids if k in base]
            b = {"start": min(x["start"] for x in bk), "finish": max(x["finish"] for x in bk)} if bk else {}
            r = {"duration": None, "total_float": None, "progress": None}
            flag = "Summary"
        else:
            c = plan["tasks"][tid]
            s, f, b = c["start"], c["finish"], base.get(tid, {})
            r = {"duration": c["duration"], "total_float": c["total_float"], "progress": t.get("progress") or 0}
            late = bool(b) and (f > b["finish"] or (not c["completed"] and status and b["finish"] <= status and (t.get("progress") or 0) < 100))
            flag = ("Completed" if c["completed"] else "Delayed" if late else "Critical" if c["critical"]
                    else "In Progress" if t.get("progress") else "Not Started")
            if flag == "Delayed" and c["critical"]:
                flag = "Delayed, Critical"
        variance = (date.fromisoformat(f) - date.fromisoformat(b["finish"])).days if b else None
        r.update(id=tid, level=str(tid).count(".") + 1, name=t.get("name", tid), type=t.get("type", "task"),
                 owner=t.get("owner"), start=s, finish=f, baseline_start=b.get("start"),
                 baseline_finish=b.get("finish"), variance_days=variance,
                 predecessors=[f"{p['id']} {p.get('type', 'FS')}{p.get('lag', 0):+d}" for p in t.get("predecessors", [])],
                 status_flag=flag)
        out.append(r)
    return out, plan


def periods(first, last, view):
    def start_of(d):
        if view == "Weekly":
            return d - timedelta(d.weekday())
        if view == "Monthly":
            return d.replace(day=1)
        if view == "Quarterly":
            return date(d.year, 3 * ((d.month - 1) // 3) + 1, 1)
        return date(d.year, 1, 1)

    def label(d):
        return {"Weekly": f"{d:%d %b %y}", "Monthly": f"{d:%b %Y}",
                "Quarterly": f"Q{(d.month - 1) // 3 + 1} {d.year}", "Yearly": str(d.year)}[view]

    out, cur = [], start_of(first)
    while cur <= last:
        nxt = start_of(cur + timedelta({"Weekly": 7, "Monthly": 32, "Quarterly": 93, "Yearly": 366}[view]))
        out.append((label(cur), cur, nxt - timedelta(1)))
        cur = nxt
    return out


def excel(data, path):
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.utils import get_column_letter
    except ImportError:
        raise ProjectError("openpyxl is not installed. Use the CSV or HTML Gantt instead.")
    items, plan = rows(data)
    wb = Workbook()
    ws = wb.active
    ws.title = "Tasks"
    banner = data["project"].get("data_label")

    def header(sheet, names):
        sheet.append(names)
        for c in sheet[sheet.max_row]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="1F3A5F")

    header(ws, FIELDS)
    for r in items:
        ws.append([safe_cell("; ".join(r[k]) if k == "predecessors" else r[k]) for k in FIELDS])
    ws.freeze_panes = "D2"
    for i, k in enumerate(FIELDS, 1):
        ws.column_dimensions[get_column_letter(i)].width = 44 if k == "name" else 18 if k in ("predecessors", "status_flag") else 13
    colors = {"Completed": ("595959", "DONE"), "Delayed": ("C00000", "LATE"), "Delayed, Critical": ("C00000", "L+CP"),
              "Critical": ("E26B0A", "CRIT"), "In Progress": ("2F75B5", "WIP"), "Not Started": ("A6A6A6", "PLAN"),
              "Summary": ("1F3A5F", "SUM")}
    dates = [date.fromisoformat(d) for r in items for d in (r["start"], r["finish"], r["baseline_start"], r["baseline_finish"]) if d]
    for view in ("Weekly", "Monthly", "Quarterly", "Yearly"):
        s = wb.create_sheet(view)
        cols = periods(min(dates), max(dates), view)
        header(s, ["ID", "Task", "Status"] + [c[0] for c in cols])
        for r in items:
            s.append([r["id"], safe_cell("   " * (r["level"] - 1) + r["name"]), r["status_flag"]])
            for n, (_, a, b) in enumerate(cols, 4):
                cell = s.cell(s.max_row, n)
                cell.alignment = Alignment(horizontal="center")
                if r["start"] <= b.isoformat() and r["finish"] >= a.isoformat():
                    color, code = colors[r["status_flag"]]
                    cell.value = "MS" if r["type"] == "milestone" else code
                    cell.fill = PatternFill("solid", fgColor=color)
                    cell.font = Font(color="FFFFFF", size=8)
                elif r["baseline_start"] and r["baseline_start"] <= b.isoformat() and r["baseline_finish"] >= a.isoformat():
                    cell.value = "base"
                    cell.font = Font(color="808080", size=8)
        s.append([])
        s.append(["Legend: DONE completed, LATE delayed, L+CP delayed and critical, CRIT critical, WIP in progress, "
                  "PLAN not started, SUM phase, MS milestone, base = baseline position only."
                  + (f" {banner}" if banner else "")])
        s.freeze_panes = "D2"
        s.column_dimensions["A"].width = 9
        s.column_dimensions["B"].width = 52
        s.column_dimensions["C"].width = 18
        for n in range(4, 4 + len(cols)):
            s.column_dimensions[get_column_letter(n)].width = 10
    wb.save(path)


PAGE = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__</title><style>
body{font:13px system-ui,sans-serif;margin:16px;background:#fff;color:#1b1b1b}button{margin:0 4px 8px 0;padding:5px 10px}
button[aria-pressed=true]{background:#1f3a5f;color:#fff}#wrap{overflow:auto;border:1px solid #ccc}
svg text{font:11px system-ui,sans-serif}.demo{background:#fff3c4;padding:6px 10px;font-weight:700;color:#000}
.s{cursor:pointer;font-weight:700}</style>
<h2>__TITLE__</h2>__BANNER__<p>__NOTE__</p>
<div id="btn"></div><div id="wrap"></div>
<p>Bar labels give status. Red = Delayed, Orange = Critical, Blue = In Progress, Gray = Not Started, Dark gray = Completed.
Thin line = baseline. Inner dark strip = actual progress. Diamond = milestone. Arrows = dependencies. Click a phase to fold it.</p>
<script>
const R=__DATA__, STATUS=__STATUS__, DAY=864e5, PX={Week:22,Month:7,Quarter:3,Year:1.2};
let view="Week", folded=new Set();
const t=d=>Date.parse(d+"T00:00:00Z"), esc=s=>String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const color=f=>f.startsWith("Delayed")?"#c00000":{Critical:"#e26b0a","In Progress":"#2f75b5",Completed:"#595959",Summary:"#1f3a5f"}[f]||"#a6a6a6";
function draw(){
 const rows=R.filter(r=>![...folded].some(p=>r.id.startsWith(p+".")));
 const all=R.flatMap(r=>[r.start,r.finish,r.baseline_start,r.baseline_finish].filter(Boolean).map(t));
 const min=Math.min(...all)-3*DAY,max=Math.max(...all)+20*DAY,px=PX[view],L=380,H=24,x=d=>L+(d-min)/DAY*px;
 const W=Math.max(x(max)+140,900),Ht=rows.length*H+30,at={};
 let s=`<svg width="${W}" height="${Ht}" role="img" aria-label="Gantt chart"><defs><marker id="a" viewBox="0 0 6 6" refX="5" refY="3" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0L6 3L0 6z" fill="#777"/></marker></defs>`;
 for(let d=min;d<max;d+=DAY){const u=new Date(d);
  const tick=view=="Week"?u.getUTCDay()==1:view=="Year"?u.getUTCDate()==1&&u.getUTCMonth()%3==0:u.getUTCDate()==1&&(view=="Month"||u.getUTCMonth()%3==0);
  if(tick){const lab=view=="Week"?u.toISOString().slice(5,10):view=="Month"?u.toISOString().slice(0,7):`Q${Math.floor(u.getUTCMonth()/3)+1} ${u.getUTCFullYear()}`;
  s+=`<line x1="${x(d)}" x2="${x(d)}" y1="16" y2="${Ht}" stroke="#ddd"/><text x="${x(d)+2}" y="12">${lab}</text>`}}
 rows.forEach((r,i)=>{const y=22+i*H,x1=x(t(r.start)),x2=x(t(r.finish)+DAY);at[r.id]={x1:r.type=="milestone"?x2-7:x1,x2,y:y+8};
  const sum=r.type=="summary";
  s+=`<text x="${(r.level-1)*12}" y="${y+12}" ${sum?`class="s" data-id="${esc(r.id)}"`:""}>${sum?(folded.has(r.id)?"▸ ":"▾ "):""}${esc((r.id+" "+r.name).slice(0,56))}</text>`;
  const tip=esc(`${r.id} ${r.name} | ${r.start} to ${r.finish} | ${r.duration??"-"} wd | ${r.status_flag} | progress ${r.progress??"-"}% | float ${r.total_float??"-"} | ${r.predecessors.join(", ")}`);
  if(r.baseline_start)s+=`<rect x="${x(t(r.baseline_start))}" y="${y+17}" width="${Math.max(2,x(t(r.baseline_finish)+DAY)-x(t(r.baseline_start)))}" height="2" fill="#555"/>`;
  let end=x2;
  if(r.type=="milestone"){s+=`<path d="M${x2} ${y+1}l7 7l-7 7l-7 -7z" fill="${color(r.status_flag)}"><title>${tip}</title></path>`;end=x2+8}
  else{s+=`<rect x="${x1}" y="${y+2}" width="${Math.max(2,x2-x1)}" height="${sum?6:13}" rx="2" fill="${color(r.status_flag)}"><title>${tip}</title></rect>`;
   if(r.progress)s+=`<rect x="${x1}" y="${y+10}" width="${(x2-x1)*r.progress/100}" height="4" fill="#111"/>`}
  if(!sum)s+=`<text x="${end+5}" y="${y+13}">${esc(r.status_flag)}</text>`});
 rows.forEach(r=>r.links.forEach(p=>{const a=at[p[0]],b=at[r.id];if(!a||!b)return;
  const sx=p[1][0]=="S"?a.x1:a.x2,ex=p[1][1]=="S"?b.x1:b.x2;
  s+=`<path d="M${sx} ${a.y}H${sx+4}V${b.y}H${ex}" fill="none" stroke="#777" stroke-width=".7" marker-end="url(#a)"/>`}));
 if(STATUS){const sx=x(t(STATUS)+DAY);s+=`<line x1="${sx}" x2="${sx}" y1="16" y2="${Ht}" stroke="#c00000" stroke-dasharray="4"/><text x="${sx+3}" y="${Ht-3}">status date</text>`}
 document.getElementById("wrap").innerHTML=s+"</svg>";
 document.querySelectorAll(".s").forEach(e=>e.onclick=()=>{const i=e.dataset.id;folded.has(i)?folded.delete(i):folded.add(i);draw()});
 document.querySelectorAll("#btn button").forEach(b=>b.setAttribute("aria-pressed",b.textContent==view));
}
Object.keys(PX).forEach(v=>{const b=document.createElement("button");b.textContent=v;b.onclick=()=>{view=v;draw()};document.getElementById("btn").append(b)});
draw();
</script></html>"""


def html_chart(data, path):
    items, plan = rows(data)
    raw = {t["id"]: [[p["id"], p.get("type", "FS")] for p in t.get("predecessors", [])] for t in data["tasks"]}
    for r in items:
        r["links"] = raw.get(r["id"], [])
    p = data["project"]
    banner = f'<div class="demo">{html.escape(p["data_label"])}</div>' if p.get("data_label") else ""
    note = " ".join([f"Project {p['id']}. Status date {p.get('status_date') or 'not set'}. Basis: {plan['basis']}."] + plan["warnings"])
    page = (PAGE.replace("__TITLE__", html.escape(p["name"] + " - Gantt")).replace("__BANNER__", banner)
            .replace("__NOTE__", html.escape(note))
            .replace("__STATUS__", json.dumps(p.get("status_date")).replace("<", "\\u003c"))
            .replace("__DATA__", json.dumps(items).replace("<", "\\u003c")))
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("project")
    ap.add_argument("--out", default="out")
    a = ap.parse_args()
    data = load(a.project)
    os.makedirs(a.out, exist_ok=True)
    p = data["project"]
    stem = os.path.join(a.out, f"{p['id']}_Gantt_{p.get('status_date') or p['start_date']}_v{p.get('version', 1)}")
    write_csv(stem + ".csv", rows(data)[0], FIELDS)
    print("Created", stem + ".csv")
    html_chart(data, stem + ".html")
    print("Created", stem + ".html")
    try:
        excel(data, stem + ".xlsx")
        print("Created", stem + ".xlsx")
    except ProjectError as e:
        print("SKIPPED Excel:", e)


if __name__ == "__main__":
    run(main)
