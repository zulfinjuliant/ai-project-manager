import copy

import pytest

from calculate_cpm import schedule
from conftest import make, task
from manage_project import change_status, progress, set_baseline
from pm_common import ProjectError
from simulate_scenario import simulate


def test_weekends_and_holidays():
    data = make(task("A", 5), task("B", 1, ["A"]))
    data["calendar"]["holidays"] = ["2026-03-04"]
    t = schedule(data)["tasks"]
    assert t["A"]["finish"] == "2026-03-09" and t["B"]["start"] == "2026-03-10"


def test_missing_calendar_or_start_date():
    for key in ("calendar", "start"):
        data = make(task("A"))
        if key == "calendar":
            del data["calendar"]
        else:
            del data["project"]["start_date"]
        with pytest.raises(ProjectError):
            schedule(data)


def test_forecast_and_completed_milestone():
    data = make(task("A", 2, actual_start="2026-03-02", actual_finish="2026-03-04", progress=100),
                task("M", 0, ["A"], type="milestone", actual_finish="2026-03-04", progress=100), task("B", 2, ["M"]))
    data["project"]["status_date"] = "2026-03-04"
    t = schedule(data, forecast=True)["tasks"]
    assert t["M"]["ef"] == 3 and t["M"]["finish"] == "2026-03-04" and t["B"]["start"] == "2026-03-05"


def test_baseline_needs_approval_and_change_request():
    data = make(task("A", 2), task("B", 2, ["A"]))
    with pytest.raises(ProjectError):
        set_baseline(data, None)
    set_baseline(data, "Sponsor")
    with pytest.raises(ProjectError, match="Re-baselining"):
        set_baseline(data, "Sponsor")
    data["change_requests"].append({"id": "CR-1", "status": "Submitted"})
    with pytest.raises(ProjectError, match="cannot move"):
        change_status(data, "CR-1", "Approved", "Sponsor")
    change_status(data, "CR-1", "Under Review", "PM")
    change_status(data, "CR-1", "Approved", "Sponsor")
    set_baseline(data, "Sponsor", "CR-1")
    assert data["baseline"]["version"] == 2 and len(data["baseline_history"]) == 1 and len(data["audit_events"]) == 4


def test_progress_update_is_audited_and_validated():
    data = make(task("A", 2))
    with pytest.raises(ProjectError):
        progress(data, "A", 120, "PM", "2026-03-02")
    progress(data, "A", 100, "PM", "2026-03-03", 10)
    assert data["tasks"][0]["actual_finish"] == "2026-03-03" and data["audit_events"][-1]["by"] == "PM"


def test_simulation_never_changes_the_project(demo):
    before = copy.deepcopy(demo)
    results = {s["id"]: simulate(demo, s) for s in demo["scenarios"]}
    assert demo == before
    assert all(results[k]["project_slip_working_days"] > 0 for k in "ABC")
    d = results["D"]["overrun"]["cpi"]
    assert d["AC"] == pytest.approx(d["PV"] * 1.12)


def test_agile_velocity_and_burndown():
    from agile_metrics import metrics
    data = {"sprints": [{"id": "S1", "status": "Closed"}, {"id": "S2", "status": "Closed"}],
            "backlog": [{"id": "a", "points": 5, "sprint": "S1", "status": "Done"},
                        {"id": "b", "points": 3, "sprint": "S2", "status": "Done"}, {"id": "c", "points": 8}]}
    r = metrics(data)
    assert (r["velocity_last_3"], r["remaining_points"], r["sprints_left_estimate"]) == (4, 8, 2)
