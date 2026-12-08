"""Expected values below were worked by hand, independently of the code."""
import pytest

from calculate_cpm import schedule
from conftest import make, task
from pm_common import ProjectError


def test_textbook_network():
    # A(3) -> B(4), C(2) -> D(5). Longest path A-B-D = 12 days; C has float 2.
    r = schedule(make(task("A", 3), task("B", 4, ["A"]), task("C", 2, ["A"]), task("D", 5, ["B", "C"])))
    t = r["tasks"]
    assert [t["C"][k] for k in ("es", "ef", "ls", "lf", "total_float")] == [3, 5, 5, 7, 2]
    assert r["critical_path"] == ["A", "B", "D"] and r["duration_working_days"] == 12


@pytest.mark.parametrize("kind,lag,es_b", [("FS", 0, 4), ("FS", -1, 3), ("FS", 2, 6), ("SS", 1, 1), ("FF", 1, 3), ("SF", 5, 3)])
def test_dependency_types_lag_and_lead(kind, lag, es_b):
    # A lasts 4, B lasts 2.
    r = schedule(make(task("A", 4), task("B", 2, [{"id": "A", "type": kind, "lag": lag}])))
    assert r["tasks"]["B"]["es"] == es_b


def test_incomplete_network_reports_no_critical_path():
    r = schedule(make(task("A", 2), task("B", 3)))
    assert not r["reliable"] and r["critical_path"] == [] and "incomplete" in r["warnings"][0]


def test_circular_dependency():
    with pytest.raises(ProjectError, match="Circular"):
        schedule(make(task("A", 1, ["B"]), task("B", 1, ["A"])))


@pytest.mark.parametrize("bad", [task("B", 1, ["ZZ"]), task("B", None), task("B", 1.5),
                                 task("B", 1, [{"id": "A", "type": "XX"}])])
def test_invalid_input(bad):
    with pytest.raises(ProjectError):
        schedule(make(task("A", 1), bad))
