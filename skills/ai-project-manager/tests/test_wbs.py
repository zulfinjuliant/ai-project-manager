import csv
import io
import json
import os

import pytest

from conftest import DEMO, ROOT, codes, make, task
from generate_gantt import rows
from generate_reports import REPORTS, build, export, to_markdown
from manage_project import import_csv
from pm_common import ProjectError, load, safe_cell

REQUIRED = ("name", "description", "deliverable", "owner", "duration", "predecessors", "priority", "status", "acceptance_criteria")


def test_duplicate_ids_and_numbering():
    assert "duplicate-id" in codes(make(task("A"), task("A")))
    data = make({"id": "1", "type": "summary", "name": "Phase"}, task("2.1", parent="1"), task("9", parent="7"))
    assert {"wbs-numbering", "orphan-task"} <= codes(data)


def test_demo_wbs_is_complete(demo):
    work = [t for t in demo["tasks"] if t["type"] != "summary"]
    assert all(k in t for t in work for k in REQUIRED)
    assert [t["id"] for t in demo["tasks"] if "parent" not in t] == [str(n) for n in range(1, 10)]
    assert len(rows(demo)[0]) == len(demo["tasks"])


def test_wbs_template_imports():
    data = import_csv(os.path.join(ROOT, "templates", "wbs-template.csv"), "X", "X", "2026-03-02")
    assert data["tasks"] and data["tasks"][-1]["predecessors"]


def test_every_report_has_required_content(demo):
    for kind in REPORTS:
        text = to_markdown(build(demo, kind))
        for needed in ("Reporting date", "Data as of", demo["project"]["name"], "## Assumptions", "## Information gaps", "DEMO DATA"):
            assert needed in text, (kind, needed)
    assert "Informasi laporan" in to_markdown(build(demo, "weekly", "id"))


def test_all_formats_export(tmp_path):
    made, skipped = export(load(DEMO), str(tmp_path), ["charter"], ["md", "docx", "pdf", "xlsx", "csv", "json"])
    assert not skipped and len(made) == 13 and all(os.path.getsize(p) for p in made)
    payload = json.load(open(next(p for p in made if "Integration-Payload" in p), encoding="utf-8"))
    assert payload["dry_run"] and payload["authorized"] is False


def test_formula_injection_is_neutralised():
    assert safe_cell("=HYPERLINK(1)").startswith("'") and safe_cell(5) == 5


def test_unknown_report():
    with pytest.raises(ProjectError):
        build(make(task("A")), "nope")


def test_reports_survive_sparse_data():
    for kind in REPORTS:
        assert "not" in to_markdown(build(make(task("A", owner=None)), kind)).lower()
