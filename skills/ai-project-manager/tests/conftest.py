import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
DEMO = os.path.join(ROOT, "templates", "telecom-demo-project.json")


def make(*tasks, **extra):
    """Small project: Mon 2026-03-02 start, Monday-Friday calendar."""
    data = {"project": {"id": "T-1", "name": "Test", "start_date": "2026-03-02"},
            "calendar": {"working_days": [0, 1, 2, 3, 4]}, "tasks": list(tasks)}
    for key in ("resources", "risks", "assumptions", "issues", "dependencies", "change_requests", "facts",
                "vendors", "quality_checks", "audit_events"):
        data[key] = []
    data.update(extra)
    return data


def task(i, duration=1, preds=(), **kw):
    links = [p if isinstance(p, dict) else {"id": p} for p in preds]
    return dict({"id": i, "name": f"Task {i}", "duration": duration, "predecessors": links, "owner": "R1"}, **kw)


def codes(data):
    from validate_project_data import validate
    return {f["code"] for f in validate(data)}


@pytest.fixture
def demo():
    from pm_common import load
    return load(DEMO)
