#!/usr/bin/env python3
"""Reports (Markdown, DOCX, PDF), Excel workbook, CSV and JSON exports from one project file.

All figures come from the same calculation modules, so schedule, cost and progress agree across files.
"""
import argparse
import html
import os
from datetime import date

import i18n

from analyze_risks import analyze, health
from calculate_cpm import schedule
from generate_gantt import FIELDS as GANTT_FIELDS, rows as gantt_rows
from pm_common import ProjectError, flat, leaves, load, run, safe_cell, save, write_csv
from validate_project_data import readiness, validate

ID_WORDS = {
    "Project Charter": "Piagam Proyek", "Project Management Plan": "Rencana Manajemen Proyek",
    "Daily Progress Report": "Laporan Kemajuan Harian", "Weekly Progress Report": "Laporan Kemajuan Mingguan",
    "Monthly Progress Report": "Laporan Kemajuan Bulanan", "Executive Project Summary": "Ringkasan Eksekutif Proyek",
    "Project Status Report": "Laporan Status Proyek", "Risk Assessment Report": "Laporan Penilaian Risiko",
    "Project Financial Report": "Laporan Keuangan Proyek", "Schedule Performance Report": "Laporan Kinerja Jadwal",
    "Resource Utilization Report": "Laporan Utilisasi Sumber Daya", "Project Health Report": "Laporan Kesehatan Proyek",
    "Steering Committee Report": "Laporan Komite Pengarah", "Project Closure Report": "Laporan Penutupan Proyek",
    "Lessons Learned Report": "Laporan Pembelajaran", "Report information": "Informasi laporan",
    "Overall status": "Status keseluruhan", "Progress and performance": "Kemajuan dan kinerja",
    "Milestones": "Tonggak", "Delayed and blocked activities": "Aktivitas terlambat dan terhambat",
    "Top risks": "Risiko utama", "Open issues": "Masalah terbuka", "Dependencies": "Ketergantungan",
    "Decisions and escalations needed": "Keputusan dan eskalasi yang diperlukan", "Financials": "Keuangan",
    "Resources": "Sumber daya", "Assumptions": "Asumsi", "Information gaps": "Kesenjangan informasi",
    "Recommended actions": "Tindakan yang disarankan", "Change requests": "Permintaan perubahan",
    "Business case": "Justifikasi bisnis", "Objectives": "Tujuan", "Scope": "Ruang lingkup",
    "Out of scope": "Di luar ruang lingkup", "Key deliverables": "Hasil utama",
    "High-level requirements": "Persyaratan tingkat tinggi", "Constraints": "Batasan",
    "Stakeholders": "Pemangku kepentingan", "Preliminary risks": "Risiko awal",
    "Success criteria": "Kriteria keberhasilan", "Approval requirements": "Persyaratan persetujuan",
    "Project identification": "Identitas proyek", "Quality Report": "Laporan Mutu",
    "Quality checks": "Pemeriksaan mutu", "Acceptance checklist": "Daftar periksa penerimaan",
    "Outstanding deliverables": "Hasil yang belum selesai"}

TBC = "TO BE CONFIRMED"
CLOSED = ("Closed", "Resolved", "Done", "Delivered", "Validated")


def fmt(v, money=False):
    if v is None:
        return "not available"
    if isinstance(v, float) and not money:
        return f"{v:.2f}"
    return f"{v:,.0f}" if money else str(v)


class Context:
    def __init__(self, data):
        self.data, self.p = data, data["project"]
        self.cur = self.p.get("currency", "")
        self.findings = validate(data)
        try:
            self.a = analyze(data)
            self.health = health(data, self.a)
        except ProjectError as e:
            self.a, self.health, self.why = None, None, str(e)
        self.names = {r["id"]: r.get("name", r["id"]) for r in data["resources"]}

    def money(self, v):
        return "not available" if v is None else f"{self.cur} {v:,.0f}".strip()

    # Each section returns (heading, [blocks]); a block is a string, a list of bullets, or a table dict.
    def table(self, head, rows):
        return {"head": head, "rows": [[str(flat(c)) for c in r] for r in rows]} if rows else "None recorded."

    def info(self):
        p = self.p
        return ("Report information", [self.table(["Field", "Value"], [
            ["Project", f"{p.get('name')} ({p.get('id')})"], ["Reporting date", date.today().isoformat()],
            ["Data as of", p.get("status_date") or "no status date recorded"], ["Project version", p.get("version", 1)],
            ["Baseline", self.baseline_text()]])])

    def baseline_text(self):
        b = self.data.get("baseline")
        if not b:
            return "none"
        return f"v{b['version']}, " + (f"approved by {b['approved_by']} on {b['approved_on']}" if b.get("approved_by") else "DRAFT, not approved")

    def status(self):
        if not self.a:
            return ("Overall status", [f"Performance not assessed: {self.why}"])
        return ("Overall status", [f"{self.health['label']}. Reasons: {'; '.join(self.health['reasons'])}.",
                                   f"Forecast finish {self.a['forecast']['finish']}; planned end date {self.p.get('end_date') or TBC}."])

    def perf(self):
        e = self.a and self.a["performance"]
        if not e:
            return ("Progress and performance", ["Not available."])
        pr = e["progress"]
        return ("Progress and performance", [self.table(["Measure", "Value"], [
            [f"Planned progress ({pr['weighting']}-weighted)", fmt(pr["planned_pct"]) + " %"],
            [f"Actual progress ({pr['weighting']}-weighted)", fmt(pr["actual_pct"]) + " %"],
            ["Schedule variance (SV)", self.money(e["SV"])], ["SPI", fmt(e["SPI"])],
            ["Cost variance (CV)", self.money(e["CV"])], ["CPI", fmt(e["CPI"])]])])

    def financial(self):
        e = self.a and self.a["performance"]
        if not e:
            return ("Financials", ["Not available."])
        total = (self.data.get("budget") or {}).get("total")
        actual = [[k, "Actual / baseline", self.money(e[k])] for k in ("BAC", "PV", "EV", "AC", "CV", "SV")]
        fore = [[k, "Forecast", self.money(e[k])] for k in ("EAC", "ETC", "VAC")]
        cats = {}
        for t in leaves(self.data):
            for k, v in (t.get("cost_breakdown") or {}).items():
                cats[k] = cats.get(k, 0) + v
        phases = []
        for s in (t for t in self.data["tasks"] if t.get("type") == "summary" and str(t["id"]).count(".") == 0):
            kids = [t for t in leaves(self.data) if t["id"].startswith(s["id"] + ".")]
            ac = None if any(t.get("progress") and t.get("budget") and t.get("actual_cost") is None for t in kids) else sum(t.get("actual_cost") or 0 for t in kids)
            phases.append([s["name"], self.money(sum(t.get("budget") or 0 for t in kids)), self.money(ac)])
        return ("Financials", [
            f"Approved total budget including contingency: {self.money(total)}. Contingency reserve: {self.money(e['contingency_reserve'])}. "
            f"Remaining against BAC: {self.money(e['remaining_budget'])}.",
            self.table(["Metric", "Kind", "Value"], actual + [["CPI", "Actual", fmt(e["CPI"])], ["SPI", "Actual", fmt(e["SPI"])]] + fore),
            f"Forecasts use the '{e['eac_method']}' method. They are projections, not recorded spend.",
            self.table(["Phase", "Budget", "Actual cost"], phases),
            self.table(["Cost category", "Budget"], [[k, self.money(v)] for k, v in cats.items()]),
            [f"Warning: {w}" for w in e["warnings"]] or "No calculation warnings."])

    def milestones(self):
        if not self.a:
            return ("Milestones", ["Not available."])
        return ("Milestones", [self.table(["ID", "Milestone", "Baseline", "Forecast / actual", "Slip (wd)", "Status"], [
            [m["id"], m["name"], m["baseline"] or "-", m["forecast"], fmt(m["slip_working_days"]),
             "Achieved" if m["achieved"] else "Delayed" if (m["slip_working_days"] or 0) > 0 else "Not yet due"]
            for m in self.a["milestones"]])])

    def delays(self):
        if not self.a:
            return ("Delayed and blocked activities", ["Not available."])
        return ("Delayed and blocked activities", [
            self.table(["ID", "Activity", "Baseline finish", "Forecast", "Slip (wd)", "Float"], [
                [d["id"], d["name"], d["baseline_finish"], d["forecast_finish"], d["slip_working_days"], d["float"]]
                for d in self.a["delayed"]]),
            "Blocked: " + (", ".join(self.a["blocked"]) or "none")])

    def critical(self):
        plan = schedule(self.data)
        if not plan["reliable"]:
            return ("Critical path (planned)", plan["warnings"])
        return ("Critical path (planned)", [self.table(["ID", "Activity", "Start", "Finish", "Days"], [
            [i, plan["tasks"][i]["name"], plan["tasks"][i]["start"], plan["tasks"][i]["finish"], plan["tasks"][i]["duration"]]
            for i in plan["critical_path"]])])

    def risks(self, all_risks=False):
        from analyze_risks import risk_register
        reg = risk_register(self.data)
        items = reg["risks"] if all_risks else reg["top10"]
        blocks = [self.table(["ID", "Risk", "P", "I", "Score", "Rating", "Owner", "Mitigation", "Status"], [
            [r.get("id"), r.get("description"), r["probability"], r["impact"], r["score"], r["rating"],
             self.names.get(r.get("owner"), r.get("owner") or "NO OWNER"), r.get("mitigation"), r.get("status")] for r in items])]
        if reg["unscored"]:
            blocks.append("Not scored (invalid probability or impact): " + ", ".join(map(str, reg["unscored"])))
        return ("Top risks", blocks)

    def heatmap(self):
        from analyze_risks import risk_register
        reg = risk_register(self.data)
        n = reg["scale"]
        return ("Risk heatmap (open risks, count)", [self.table(["Probability \\ Impact"] + [str(i) for i in range(1, n + 1)],
                [[p + 1] + reg["heatmap"][p] for p in reversed(range(n))])])

    def issues(self):
        items = [i for i in self.data["issues"] if i.get("status") not in CLOSED]
        today = self.p.get("status_date") or ""
        return ("Open issues", [self.table(["ID", "Issue", "Severity", "Owner", "Due", "Plan", "Status"], [
            [i.get("id"), i.get("description"), i.get("severity"), self.names.get(i.get("owner"), i.get("owner") or "NO OWNER"),
             str(i.get("due_date")) + (" OVERDUE" if i.get("due_date") and i["due_date"] < today else ""),
             i.get("resolution_plan"), i.get("status")] for i in items])])

    def dependencies(self):
        return ("Dependencies", [self.table(["ID", "Dependency", "Type", "Owner", "Required", "Impact", "Status"], [
            [d.get(k, "") for k in ("id", "description", "scope", "owner", "required_date", "impact", "status")]
            for d in self.data["dependencies"]])])

    def escalations(self):
        items = list((self.a or {}).get("escalations", []))
        items += [f"{c['id']} awaits a decision ({c.get('status')}): {c.get('description')}"
                  for c in self.data["change_requests"] if c.get("status") in ("Submitted", "Under Review")]
        return ("Decisions and escalations needed", [items or "None identified from recorded data."])

    def actions(self):
        items = [f"{w['item']} ({w['severity']}): {w['explanation']} Evidence: {w['evidence']} Action: {w['action']}"
                 for w in (self.a or {}).get("warnings", [])]
        return ("Recommended actions", ["Rule-based warnings. Recommendations need a human decision.", items or "No warnings raised."])

    def resources(self):
        if not self.a:
            return ("Resources", ["Not available."])
        return ("Resources", [self.table(["Resource", "Role", "Capacity %", "Avg use %", "Peak %", "Planned h", "Actual h", "Flags"], [
            [r["name"], r["role"], r["capacity_pct"], r["average_utilization_pct"], r["peak_pct"] or "-",
             r["planned_hours"], r["actual_hours"], r["flags"] or "-"] for r in self.a["resources"]])])

    def outstanding(self):
        return ("Outstanding deliverables", [self.table(["WBS", "Deliverable", "Owner", "Progress %", "Acceptance criteria"], [
            [t["id"], t.get("deliverable"), self.names.get(t.get("owner"), t.get("owner") or "NO OWNER"), t.get("progress") or 0,
             t.get("acceptance_criteria") or TBC]
            for t in leaves(self.data) if t.get("type") != "milestone" and t.get("deliverable") and (t.get("progress") or 0) < 100])])

    def quality(self):
        keys = ("id", "deliverable", "requirement", "test_plan", "result", "defects", "non_conformance",
                "corrective_action", "verification", "signoff")
        return [("Quality checks", [self.table([k.replace("_", " ") for k in keys],
                [[q.get(k, "") for k in keys] for q in self.data["quality_checks"]])]),
                ("Acceptance checklist", [self.table(["WBS", "Deliverable", "Criterion", "Pass / Fail / Not tested"], [
                    [t["id"], t.get("deliverable"), t.get("acceptance_criteria") or TBC, ""]
                    for t in leaves(self.data) if t.get("type") != "milestone"])])]

    def changes(self):
        return ("Change requests", [self.table(["ID", "Description", "Requestor", "Status", "Schedule", "Budget", "Approved by"], [
            [c.get(k) or "-" for k in ("id", "description", "requestor", "status", "schedule_impact", "budget_impact", "approved_by")]
            for c in self.data["change_requests"]])])

    def assumptions(self):
        items = [f"{a.get('id')}: {a.get('description')} (validation: {a.get('status', 'Open')})" for a in self.data["assumptions"]]
        return ("Assumptions", [items or "None recorded."])

    def gaps(self):
        items = [f["message"] for f in self.findings]
        r = readiness(self.data)
        for key, label in (("suggested_risks", "Suggested risk to assess"), ("suggested_kpis", "Suggested KPI to agree"),
                           ("suggested_quality_checks", "Suggested quality check to agree")):
            items += [f"{label}: {x}" for x in self.p.get(key, [])]
        items += [f"Not provided: {m}" for m in r["missing"]]
        return ("Information gaps", [f"Planning completeness {r['score']}/100. {r['note']}", items or "No gaps detected by automated checks."])

    def listing(self, title, key):
        return (title, [self.p.get(key) or TBC])

    def charter(self):
        p = self.p
        return [("Project identification", [self.table(["Field", "Value"], [
                    ["Title", p.get("name")], ["Project ID", p.get("id")], ["Sponsor", p.get("sponsor") or TBC],
                    ["Project manager", p.get("manager") or TBC], ["Methodology", p.get("methodology") or TBC],
                    ["Start / end", f"{p.get('start_date') or TBC} / {p.get('end_date') or TBC}"]])]),
                ("Business case", [p.get("business_case") or TBC]), self.listing("Objectives", "objectives"),
                self.listing("Scope", "scope"), self.listing("Out of scope", "out_of_scope"),
                ("Key deliverables", [sorted({t["deliverable"] for t in leaves(self.data) if t.get("deliverable")}) or TBC]),
                self.listing("High-level requirements", "requirements"), self.listing("Constraints", "constraints"),
                self.assumptions(),
                ("Stakeholders", [self.table(["Name", "Role", "Interest"], [[s.get("name"), s.get("role"), s.get("interest")]
                                                                           for s in self.data.get("stakeholders", [])])]),
                self.risks(), self.listing("Success criteria", "success_criteria"),
                self.listing("Approval requirements", "approvals")]

    def plan_doc(self):
        raci = self.data.get("raci") or {}
        teams = sorted({k for row in raci.values() for k in row})
        comms = self.data.get("communications", [])
        return self.charter() + [
            self.milestones(), self.critical(),
            ("Work breakdown structure", [self.table(["WBS", "Name", "Owner", "Days", "Deliverable", "Acceptance criteria"], [
                [t["id"], t.get("name"), self.names.get(t.get("owner"), t.get("owner", "")), t.get("duration", ""),
                 t.get("deliverable", ""), t.get("acceptance_criteria", "")] for t in self.data["tasks"]])]),
            ("RACI", [self.table(["WBS"] + teams, [[k] + [v.get(x, "") for x in teams] for k, v in raci.items()])]),
            ("Communication plan", [self.table(["Audience", "Purpose", "Channel", "Frequency", "Owner", "Escalation"], [
                [c.get(k, "") for k in ("audience", "purpose", "channel", "frequency", "owner", "escalation")] for c in comms])]),
            ("Quality", [self.table(["ID", "Deliverable", "Check", "Result", "Sign-off"], [
                [q.get(k, "") for k in ("id", "deliverable", "check", "result", "signoff")] for q in self.data["quality_checks"]])]),
            ("Procurement and vendors", [self.table(["Vendor", "Contract", "Value", "PO", "SLA", "Performance"], [
                [v.get(k, "") for k in ("name", "contract_id", "contract_value", "purchase_order", "sla", "performance")]
                for v in self.data["vendors"]])]),
            ("Change control", ["Changes move Submitted, Under Review, then Approved, Rejected or Deferred, then Implemented. "
                                "Only an Approved change may alter the baseline."])]

    def closure(self):
        open_tasks = [t["id"] for t in leaves(self.data) if (t.get("progress") or 0) < 100]
        head = ("Closure readiness", [
            "DRAFT: the project is NOT ready to close." if open_tasks else "All tasks are recorded complete. Formal sign-off still required.",
            f"Incomplete tasks ({len(open_tasks)}): {', '.join(open_tasks) or 'none'}"])
        q = ("Acceptance and sign-off", [self.table(["ID", "Deliverable", "Check", "Result", "Sign-off"], [
            [x.get(k, "") for k in ("id", "deliverable", "check", "result", "signoff")] for x in self.data["quality_checks"]])])
        return [head, self.perf(), self.financial(), self.milestones(), q, self.issues(), self.changes(), self.lessons()]

    def lessons(self):
        return ("Lessons learned", [self.table(["Area", "What happened", "Recommendation", "Recorded by"], [
            [x.get(k, "") for k in ("area", "observation", "recommendation", "by")] for x in self.data.get("lessons", [])])])


REPORTS = {
    "charter": ("Project Charter", lambda c: c.charter()),
    "pmp": ("Project Management Plan", lambda c: c.plan_doc()),
    "daily": ("Daily Progress Report", lambda c: [c.status(), c.delays(), c.issues(), c.escalations()]),
    "weekly": ("Weekly Progress Report", lambda c: [c.status(), c.perf(), c.milestones(), c.delays(), c.outstanding(), c.risks(), c.issues(), c.escalations(), c.actions()]),
    "monthly": ("Monthly Progress Report", lambda c: [c.status(), c.perf(), c.financial(), c.milestones(), c.delays(), c.risks(), c.changes(), c.resources()]),
    "executive": ("Executive Project Summary", lambda c: [c.status(), c.perf(), c.escalations()]),
    "status": ("Project Status Report", lambda c: [c.status(), c.perf(), c.milestones(), c.delays(), c.outstanding(), c.issues()]),
    "risk": ("Risk Assessment Report", lambda c: [c.risks(True), c.heatmap(), c.issues(), c.dependencies(), c.actions()]),
    "financial": ("Project Financial Report", lambda c: [c.financial(), c.changes()]),
    "schedule": ("Schedule Performance Report", lambda c: [c.perf(), c.milestones(), c.delays(), c.critical()]),
    "resource": ("Resource Utilization Report", lambda c: [c.resources()]),
    "health": ("Project Health Report", lambda c: [c.status(), c.perf(), c.actions()]),
    "steering": ("Steering Committee Report", lambda c: [c.status(), c.perf(), c.financial(), c.milestones(), c.risks(), c.escalations(), c.changes()]),
    "closure": ("Project Closure Report", lambda c: c.closure()),
    "lessons": ("Lessons Learned Report", lambda c: [c.lessons()]),
    "quality": ("Quality Report", lambda c: c.quality()),
}


def build(data, kind, lang="en", ctx=None):
    if kind not in REPORTS:
        raise ProjectError(f"Unknown report '{kind}'. Choose from: {', '.join(REPORTS)}")
    c = ctx or Context(data)
    title, make = REPORTS[kind]
    sections = [c.info()] + make(c) + [c.assumptions(), c.gaps()]
    unique = list({h: (h, b) for h, b in sections}.values())
    tr = (lambda s: ID_WORDS.get(s, s)) if lang == "id" else (lambda s: s)
    return {"title": f"{tr(title)}: {data['project']['name']}", "banner": data["project"].get("data_label"),
            "sections": [(tr(h), [i18n.table(x) for x in b] if lang == "id" else b) for h, b in unique]}


def to_markdown(doc):
    cell = lambda s: html.escape(s, quote=False).replace("|", "\\|").replace("\n", " ")
    out = [f"# {doc['title']}", ""]
    if doc["banner"]:
        out += [f"> **{doc['banner']}**", ""]
    for head, blocks in doc["sections"]:
        out += [f"## {head}", ""]
        for b in blocks:
            if isinstance(b, dict):
                out.append("| " + " | ".join(map(cell, b["head"])) + " |")
                out.append("|" + "---|" * len(b["head"]))
                out += ["| " + " | ".join(map(cell, r)) + " |" for r in b["rows"]]
            elif isinstance(b, list):
                out += [f"- {x}" for x in b]
            else:
                out.append(str(b))
            out.append("")
    return "\n".join(out)


def to_docx(doc, path):
    from docx import Document
    from docx.enum.section import WD_ORIENT
    from docx.shared import Inches, Pt
    d = Document()
    s = d.sections[0]
    s.orientation, s.page_width, s.page_height = WD_ORIENT.LANDSCAPE, s.page_height, s.page_width
    s.left_margin = s.right_margin = Inches(0.7)
    d.styles["Normal"].font.size = Pt(10)
    clean = lambda x: "".join(ch for ch in str(x) if ch >= " " or ch in "\n\t")
    d.add_heading(clean(doc["title"]), 0)
    if doc["banner"]:
        d.add_paragraph().add_run(clean(doc["banner"])).bold = True
        s.header.paragraphs[0].text = clean(doc["banner"])
    for head, blocks in doc["sections"]:
        d.add_heading(head, 1)
        for b in blocks:
            if isinstance(b, dict):
                t = d.add_table(rows=1, cols=len(b["head"]))
                t.style = "Light Grid Accent 1"
                for i, h in enumerate(b["head"]):
                    t.rows[0].cells[i].text = clean(h)
                for r in b["rows"]:
                    for i, v in enumerate(r):
                        t.add_row() if i == 0 else None
                        t.rows[-1].cells[i].text = clean(v)
            elif isinstance(b, list):
                for x in b:
                    d.add_paragraph(clean(x), style="List Bullet")
            else:
                d.add_paragraph(clean(b))
    d.save(path)


def to_pdf(doc, path):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    st = getSampleStyleSheet()
    small = st["BodyText"].clone("small", fontSize=7.5, leading=9)
    P = lambda s, style=st["BodyText"]: Paragraph(html.escape(str(s), quote=False), style)
    pdf = SimpleDocTemplate(path, pagesize=landscape(A4), leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36,
                            title=doc["title"])
    flow = [P(doc["title"], st["Title"])]
    if doc["banner"]:
        flow.append(P(doc["banner"], st["Heading3"]))
    for head, blocks in doc["sections"]:
        flow.append(P(head, st["Heading2"]))
        for b in blocks:
            if isinstance(b, dict):
                cols = [b["head"]] + b["rows"]
                weight = [min(max(max(len(r[i]) for r in cols), 6), 45) for i in range(len(b["head"]))]
                t = Table([[P(c, small) for c in r] for r in cols], repeatRows=1,
                          colWidths=[pdf.width * w / sum(weight) for w in weight])
                t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                       ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#d6e0ee"))]))
                flow.append(t)
            else:
                flow += [P(("• " if isinstance(b, list) else "") + str(x)) for x in (b if isinstance(b, list) else [b])]
            flow.append(Spacer(1, 6))

    def footer(canvas, d):
        canvas.setFont("Helvetica", 7)
        canvas.drawString(36, 20, f"{doc['banner'] or ''}   Page {d.page}")

    pdf.build(flow, onFirstPage=footer, onLaterPages=footer)


TASK_FIELDS = ["id", "type", "parent", "name", "description", "deliverable", "owner", "duration", "start", "finish",
               "predecessors", "priority", "status", "progress", "acceptance_criteria", "actual_start", "actual_finish",
               "budget", "actual_cost", "origin", "source"]
RISK_FIELDS = ["id", "description", "category", "probability", "impact", "score", "rating", "owner", "mitigation", "contingency", "status"]
ISSUE_FIELDS = ["id", "description", "severity", "impact", "owner", "due_date", "resolution_plan", "status"]
RESOURCE_FIELDS = ["id", "name", "department", "role", "skills", "capacity_pct", "availability"]


def task_rows(data):
    gantt = {r["id"]: r for r in gantt_rows(data)[0]}
    out = []
    for t in data["tasks"]:
        g = gantt.get(t["id"], {})
        out.append(dict(t, start=g.get("start"), finish=g.get("finish"),
                        predecessors=[f"{p['id']}:{p.get('type', 'FS')}:{p.get('lag', 0)}" for p in t.get("predecessors", [])]))
    return out


def workbook(ctx, path):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    from analyze_risks import risk_register
    data = ctx.data
    wb = Workbook()
    wb.remove(wb.active)

    def sheet(name, head, body, formulas=False):
        ws = wb.create_sheet(name)
        ws.append(head)
        for r in body:
            ws.append([v if formulas and str(v).startswith("=") else safe_cell(flat(v)) for v in r])
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="1F3A5F")
        for i, h in enumerate(head, 1):
            ws.column_dimensions[get_column_letter(i)].width = 40 if h in ("name", "description", "Metric") else 16
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.freeze_panes = "B2"
        return ws

    reg = risk_register(data)
    tasks = task_rows(data)
    sheet("About", ["Field", "Value"], [["Project", data["project"]["name"]], ["Project ID", data["project"]["id"]],
          ["Status date", data["project"].get("status_date")], ["Version", data["project"].get("version", 1)],
          ["Data label", data["project"].get("data_label")], ["Baseline", ctx.baseline_text()]])
    sched = ["id", "name", "owner", "start", "finish", "duration", "predecessors", "priority", "status", "progress", "actual_start", "actual_finish"]
    sheet("Schedule", sched, [[t.get(k) for k in sched] for t in tasks if t.get("type") != "summary"])
    sheet("WBS", TASK_FIELDS, [[t.get(k) for k in TASK_FIELDS] for t in tasks])
    g = gantt_rows(data)[0]
    sheet("Gantt data", GANTT_FIELDS, [[r.get(k) for k in GANTT_FIELDS] for r in g])
    raci = data.get("raci") or {}
    teams = sorted({k for row in raci.values() for k in row})
    ws = sheet("RACI", ["WBS"] + teams + ["Accountable count", "Check"], [
        [k] + [v.get(x, "") for x in teams] + ["", ""] for k, v in raci.items()])
    if teams:
        last = get_column_letter(len(teams) + 1)
        n = get_column_letter(len(teams) + 2)
        for i in range(2, len(raci) + 2):
            ws[f"{n}{i}"] = f'=COUNTIF(B{i}:{last}{i},"*A*")'
            ws[f"{get_column_letter(len(teams) + 3)}{i}"] = f'=IF({n}{i}<>1,"Check accountable",IF(COUNTIF(B{i}:{last}{i},"*R*")=0,"No responsible","OK"))'
    ws = sheet("Risks", RISK_FIELDS, [[r.get(k) for k in RISK_FIELDS] for r in reg["risks"]])
    for i in range(2, len(reg["risks"]) + 2):
        ws[f"F{i}"] = f"=D{i}*E{i}"
    sheet("Assumptions", ["id", "description", "owner", "due_date", "status"],
          [[a.get(k) for k in ("id", "description", "owner", "due_date", "status")] for a in data["assumptions"]])
    sheet("Issues", ISSUE_FIELDS, [[a.get(k) for k in ISSUE_FIELDS] for a in data["issues"]])
    dep = ["id", "description", "scope", "owner", "required_date", "impact", "status"]
    sheet("Dependencies", dep, [[a.get(k) for k in dep] for a in data["dependencies"]])
    lv = leaves(data)
    n = len(lv) + 1
    sheet("Budget", ["id", "name", "budget", "actual_cost", "progress", "earned_value", "remaining"], [
        [t["id"], t.get("name"), t.get("budget"), t.get("actual_cost"), t.get("progress") or 0,
         f"=C{i}*E{i}/100", f'=IF(D{i}="",IF(E{i}=0,C{i},"missing actual"),C{i}-D{i})']
        for i, t in enumerate(lv, 2)], formulas=True)
    res = ["task", "resource", "allocation", "planned_hours", "actual_hours"]
    sheet("Resource allocation", res, [[t["id"], a.get("resource"), a.get("allocation"), a.get("planned_hours"), a.get("actual_hours")]
                                       for t in lv for a in t.get("assignments", [])])
    sheet("Resources", RESOURCE_FIELDS, [[r.get(k) for k in RESOURCE_FIELDS] for r in data["resources"]])
    e = (ctx.a or {}).get("performance") or {}
    missing = e.get("AC") is None
    sheet("Dashboard data", ["Metric", "Value"], [
        ["BAC", f"=SUM(Budget!C2:C{n})"], ["AC", "not available" if missing else f"=SUM(Budget!D2:D{n})"],
        ["EV", f"=SUM(Budget!F2:F{n})"], ["PV (from baseline at status date)", e.get("PV")],
        ["CPI", "not available" if missing else '=IF(B3=0,"undefined",B4/B3)'],
        ["SPI", '=IF(N(B5)=0,"undefined",B4/B5)'],
        ["Open issues", sum(i.get("status") not in CLOSED for i in data["issues"])],
        ["High and critical risks", len(reg["high_critical"])],
        ["Health", (ctx.health or {}).get("label", "not assessed")]], formulas=True)
    wb.save(path)


def export(data, out, kinds, formats, lang="en"):
    os.makedirs(out, exist_ok=True)
    ctx = Context(data)
    p = data["project"]
    stamp = f"{p.get('status_date') or date.today().isoformat()}_v{p.get('version', 1)}"
    path = lambda name, ext: os.path.join(out, f"{p['id']}_{name}_{stamp}.{ext}")
    made, skipped = [], []

    def attempt(target, fn):
        try:
            fn(target)
            made.append(target)
        except ImportError as e:
            skipped.append(f"{os.path.basename(target)}: missing package '{e.name}'")

    def text(target, doc):
        with open(target, "w", encoding="utf-8") as f:
            f.write(to_markdown(doc))

    for kind in kinds:
        doc = build(data, kind, lang, ctx)
        name = REPORTS[kind][0].replace(" ", "-")
        for fmt_ in formats:
            if fmt_ == "md":
                attempt(path(name, "md"), lambda t: text(t, doc))
            elif fmt_ == "docx":
                attempt(path(name, "docx"), lambda t: to_docx(doc, t))
            elif fmt_ == "pdf":
                attempt(path(name, "pdf"), lambda t: to_pdf(doc, t))
    if "xlsx" in formats:
        attempt(path("Project-Workbook", "xlsx"), lambda t: workbook(ctx, t))
    if "csv" in formats:
        from analyze_risks import risk_register
        attempt(path("Task-List", "csv"), lambda t: write_csv(t, task_rows(data), TASK_FIELDS))
        attempt(path("Project-Data", "csv"), lambda t: write_csv(t, [{"field": k, "value": v} for k, v in p.items()], ["field", "value"]))
        attempt(path("Resource-List", "csv"), lambda t: write_csv(t, data["resources"], RESOURCE_FIELDS))
        attempt(path("Risk-Register", "csv"), lambda t: write_csv(t, risk_register(data)["risks"], RISK_FIELDS))
        attempt(path("Issue-Register", "csv"), lambda t: write_csv(t, data["issues"], ISSUE_FIELDS))
    if "json" in formats:
        meta = {"project_id": p["id"], "status_date": p.get("status_date"), "version": p.get("version", 1),
                "data_label": p.get("data_label")}
        deps = [{"from": q["id"], "to": t["id"], "type": q.get("type", "FS"), "lag": q.get("lag", 0)}
                for t in leaves(data) for q in t.get("predecessors", [])]
        attempt(path("Project-Records", "json"), lambda t: save(t, data))
        attempt(path("Project-Config", "json"), lambda t: save(t, dict(meta, calendar=data.get("calendar"), settings={
            k: p.get(k) for k in ("methodology", "language", "currency", "progress_weighting", "risk_config", "health_thresholds")})))
        attempt(path("Dependencies", "json"), lambda t: save(t, dict(meta, dependencies=deps)))
        attempt(path("Integration-Payload", "json"), lambda t: save(t, dict(meta, dry_run=True, authorized=False, items=[
            {"external_key": f"{p['id']}:{r['id']}", "title": r.get("name"), "assignee": r.get("owner"), "start": r.get("start"),
             "due": r.get("finish"), "status": r.get("status")} for r in task_rows(data) if r.get("type") != "summary"])))
    return made, skipped


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("project")
    ap.add_argument("--report", default="weekly", help="comma list, 'all' or 'none': " + ", ".join(REPORTS))
    ap.add_argument("--format", default="md", help="comma list of md,docx,pdf,xlsx,csv,json")
    ap.add_argument("--lang", default=None, choices=["en", "id"])
    ap.add_argument("--out", default="out")
    a = ap.parse_args()
    data = load(a.project)
    kinds = list(REPORTS) if a.report == "all" else [] if a.report == "none" else a.report.split(",")
    unknown = [k for k in kinds if k not in REPORTS]
    formats = a.format.split(",")
    bad = [f for f in formats if f not in ("md", "docx", "pdf", "xlsx", "csv", "json")]
    if unknown or bad:
        raise ProjectError(f"Unknown report or format: {', '.join(unknown + bad)}")
    made, skipped = export(data, a.out, kinds, formats, a.lang or data["project"].get("language", "en"))
    for m in made:
        print("Created", m)
    for s in skipped:
        print("SKIPPED", s)


if __name__ == "__main__":
    run(main)
