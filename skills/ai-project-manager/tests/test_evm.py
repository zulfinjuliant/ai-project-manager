import pytest

from calculate_evm import evm, performance
from conftest import make, task
from pm_common import ProjectError


def test_independent_example():
    # BAC 1000, PV 500, EV 400, AC 500
    r = evm(1000, 500, 400, 500)
    assert (r["CV"], r["SV"], r["CPI"], r["SPI"]) == (-100, -100, 0.8, 0.8)
    assert (r["EAC"], r["ETC"], r["VAC"]) == (1250, 750, -250)
    assert evm(1000, 500, 400, 500, "atypical")["EAC"] == 1100
    assert evm(1000, 500, 400, 500, "composite")["EAC"] == pytest.approx(500 + 600 / 0.64)


def test_zero_denominators():
    r = evm(1000, 0, 0, 0)
    assert r["CPI"] is None and r["SPI"] is None and r["EAC"] is None and r["warnings"]
    assert evm(1000, 100, 0, 50)["EAC"] is None


def test_missing_actual_cost():
    r = evm(1000, 500, 400, None)
    assert r["AC"] is None and r["CV"] is None and r["VAC"] is None and "missing" in r["warnings"][0]


def test_negative_rejected():
    with pytest.raises(ProjectError):
        evm(-1, 0, 0, 0)


def test_weighted_progress_is_not_a_simple_average():
    data = make(task("A", 1, budget=900, progress=100, actual_cost=900), task("B", 1, ["A"], budget=100, progress=0))
    data["project"]["status_date"] = "2026-03-02"
    data["baseline"] = {"tasks": {"A": {"start": "2026-03-02", "finish": "2026-03-02", "budget": 900},
                                  "B": {"start": "2026-03-03", "finish": "2026-03-03", "budget": 100}}}
    assert performance(data)["progress"]["actual_pct"] == 90
    data["tasks"][0]["actual_cost"] = None
    assert performance(data)["AC"] is None


def test_demo_totals_agree_with_direct_sums(demo):
    r = performance(demo)
    work = [t for t in demo["tasks"] if t["type"] != "summary"]
    assert r["BAC"] == sum(t["budget"] for t in work)
    assert r["AC"] == sum(t.get("actual_cost") or 0 for t in work)
    assert r["EV"] == pytest.approx(sum(t["budget"] * t["progress"] / 100 for t in work))
    assert r["BAC"] + demo["budget"]["contingency"] == demo["budget"]["total"]
