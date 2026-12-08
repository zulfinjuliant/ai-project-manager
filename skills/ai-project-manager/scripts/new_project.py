#!/usr/bin/env python3
"""Create a starter project file from an industry profile (templates/industries.json), in English or Indonesian.

Durations, roles and risks are template suggestions, not facts. Budget, end date, sponsor and risk scores are left empty.
"""
import argparse
import os

from pm_common import ProjectError, load_profiles, parse_date, run, save

TEXT = {"en": {"summary": "{} Review template estimates with the team.", "accept": "{} reviewed and accepted by the accountable owner",
               "gate": "Gate evidence reviewed and recorded", "done": "{} complete",
               "assume": "Durations, roles and dependencies come from a generic template and are not yet confirmed",
               "label": "TEMPLATE DRAFT - unconfirmed estimates"},
        "id": {"summary": "{} Tinjau estimasi template bersama tim.", "accept": "{} ditinjau dan diterima oleh penanggung jawab",
               "gate": "Bukti gate ditinjau dan dicatat", "done": "{} selesai",
               "assume": "Durasi, peran, dan ketergantungan berasal dari template umum dan belum dikonfirmasi",
               "label": "DRAF TEMPLATE - estimasi belum dikonfirmasi"}}


def build(industry, project_id, name, start, lang="en"):
    profiles = load_profiles()
    if industry not in profiles:
        raise ProjectError(f"Unknown industry '{industry}'. Choose from: {', '.join(profiles)}")
    if lang not in TEXT:
        raise ProjectError("Language must be 'en' or 'id'.")
    if not parse_date(start, "start date"):
        raise ProjectError("A start date is required.")
    prof, text = profiles[industry], TEXT[lang]
    tasks, raci, gates, previous = [], {}, [], []
    for n, phase in enumerate(prof["phases"], 1):
        tasks.append({"id": str(n), "type": "summary", "name": phase[lang]})
        group = []  # tasks running side by side
        for m, (en, idn, days, role, den, did, parallel) in enumerate(phase["tasks"], 1):
            tid = f"{n}.{m}"
            if parallel and group:
                preds = next(t for t in tasks if t["id"] == group[0])["predecessors"]
                group.append(tid)
            else:
                preds = [{"id": i, "type": "FS", "lag": 0} for i in (group or previous)]
                group = [tid]
            title, deliverable = (en, den) if lang == "en" else (idn, did)
            tasks.append({"id": tid, "parent": str(n), "type": "task", "name": title, "description": title,
                          "deliverable": deliverable, "acceptance_criteria": text["accept"].format(deliverable),
                          "owner": role, "duration": days, "predecessors": list(preds), "priority": "Medium",
                          "status": "Not Started", "progress": 0, "origin": "recommendation",
                          "assignments": [{"resource": role, "allocation": 100}]})
            raci[tid] = {"PM": "RA"} if role == "PM" else {role: "R", "PM": "A"}
            raci[tid]["SPONSOR"] = "I"
        gate = f"{n}.{len(phase['tasks']) + 1}"
        title = text["done"].format(phase[lang])
        # every task of the phase feeds the gate, so no branch is left open-ended
        tasks.append({"id": gate, "parent": str(n), "type": "milestone", "name": title, "description": title,
                      "deliverable": title, "acceptance_criteria": text["gate"], "owner": "PM", "duration": 0,
                      "predecessors": [{"id": f"{n}.{m}", "type": "FS", "lag": 0} for m in range(1, len(phase["tasks"]) + 1)],
                      "priority": "High", "status": "Not Started", "progress": 0, "origin": "recommendation"})
        raci[gate] = {"PM": "RA", "SPONSOR": "I"}
        gates.append(gate)
        previous = [gate]
    return {"schema_version": "1.0",
            "project": {"id": project_id, "name": name, "start_date": start, "version": 1, "language": lang,
                        "industry": industry, "methodology": prof["methodology"], "data_label": text["label"],
                        "suggested_risks": [r[lang] for r in prof["risks"]], "suggested_kpis": [k[lang] for k in prof["kpis"]],
                        "suggested_quality_checks": [c[lang] for c in prof["checks"]]},
            "calendar": {"working_days": [0, 1, 2, 3, 4], "holidays": []},
            "resources": [{"id": k, "name": v[lang], "role": v[lang], "capacity_pct": 100} for k, v in prof["roles"].items()],
            "tasks": tasks, "milestone_sequence": gates, "raci": raci,
            "assumptions": [{"id": "ASM-001", "description": text["assume"], "owner": "PM", "status": "Open"}],
            "risks": [], "issues": [], "dependencies": [], "change_requests": [], "facts": [], "vendors": [],
            "quality_checks": [], "audit_events": []}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--list", action="store_true", help="list industry profiles")
    ap.add_argument("--industry", default="general")
    ap.add_argument("--id")
    ap.add_argument("--name")
    ap.add_argument("--start")
    ap.add_argument("--lang", default="en", choices=["en", "id"])
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.list:
        for key, p in load_profiles().items():
            print(f"{key:16}{p['name']['en']} / {p['name']['id']}")
        return
    if not all((a.id, a.name, a.start, a.out)):
        raise ProjectError("--id, --name, --start and --out are required.")
    if os.path.exists(a.out):
        raise ProjectError(f"{a.out} already exists. Choose another name so no project is overwritten.")
    save(a.out, build(a.industry, a.id, a.name, a.start, a.lang))
    print("Created", a.out)


if __name__ == "__main__":
    run(main)
