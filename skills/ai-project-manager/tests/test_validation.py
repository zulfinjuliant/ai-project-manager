from conftest import codes, make, task
from manage_project import set_baseline


def test_demo_has_no_errors(demo):
    from validate_project_data import validate
    assert [f for f in validate(demo) if f["level"] == "error"] == []


def test_missing_start_date():
    data = make(task("A"))
    del data["project"]["start_date"]
    assert "missing-start-date" in codes(data)


def test_conflicting_dates_and_missing_sources():
    data = make(task("A"), facts=[
        {"field": "end_date", "value": "2026-05-01", "origin": "source", "source": {"document": "a.pdf"}},
        {"field": "end_date", "value": "2026-06-01", "origin": "source"}])
    assert {"conflicting-dates", "missing-source"} <= codes(data)


def test_end_before_start():
    data = make(task("A"))
    data["project"]["end_date"] = "2026-01-01"
    assert "conflicting-dates" in codes(data)


def test_dependencies():
    assert "invalid-dependency" in codes(make(task("A", 1, ["nope"])))
    assert "circular-dependency" in codes(make(task("A", 1, ["B"]), task("B", 1, ["A"])))


def test_milestone_sequence():
    data = make(task("A", 3), task("M1", 0, ["A"], type="milestone"), task("M2", 0, ["M1"], type="milestone"),
                milestone_sequence=["A", "M1"])
    assert "milestone-sequence" not in codes(data)
    data["milestone_sequence"] = ["M2", "A", "NOPE"]
    data["tasks"][2]["predecessors"] = [{"id": "A", "lag": 5}]
    assert "milestone-sequence" in codes(data)


def test_budget_checks():
    assert "invalid-budget" in codes(make(task("A", budget=100), budget={"total": 500, "contingency": 10}))
    assert "invalid-budget" in codes(make(task("A", budget=-5)))
    assert "missing-actual-cost" in codes(make(task("A", budget=100, progress=50)))


def test_progress_and_owners():
    assert "invalid-progress" in codes(make(task("A", progress=101)))
    assert "missing-owner" in codes(make(task("A", owner=None)))
    assert "missing-risk-owner" in codes(make(task("A"), risks=[{"id": "R1", "probability": 1, "impact": 1}]))


def test_overallocation():
    half = [{"resource": "R1", "allocation": 60}]
    data = make(task("S"), task("A", 2, ["S"], assignments=half), task("B", 2, ["S"], assignments=half),
                resources=[{"id": "R1", "capacity_pct": 100}])
    assert "overallocation" in codes(data)


def test_unapproved_changes():
    assert "unapproved-change" in codes(make(task("A"), change_requests=[
        {"id": "CR1", "status": "Submitted", "applied_to_baseline": True}]))
    assert "unapproved-change" in codes(make(task("A"), change_requests=[{"id": "CR1", "status": "Approved"}]))


def test_silent_baseline_edit_is_detected():
    data = make(task("A"))
    set_baseline(data, "Sponsor")
    data["baseline"]["tasks"]["A"]["finish"] = "2027-01-01"
    assert "baseline" in codes(data)


def test_raci():
    assert "raci" in codes(make(task("A"), raci={"A": {"x": "A", "y": "A"}}))
