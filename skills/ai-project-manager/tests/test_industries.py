import pytest

from calculate_cpm import schedule
from generate_reports import build as report, to_markdown
from new_project import build
from pm_common import ProjectError, load, load_profiles, save
from validate_project_data import validate


@pytest.mark.parametrize("industry", list(load_profiles()))
@pytest.mark.parametrize("lang", ["en", "id"])
def test_profile_makes_a_clean_project(industry, lang, tmp_path):
    save(tmp_path / "p.json", build(industry, "X-1", "X", "2027-01-04", lang))
    data = load(tmp_path / "p.json")
    assert validate(data) == []
    plan = schedule(data)
    assert plan["reliable"] and plan["critical_path"]
    assert "budget" not in data and "end_date" not in data["project"] and data["risks"] == []


def test_parallel_tasks_share_a_start():
    t = schedule(build("construction", "X", "X", "2027-01-04"))["tasks"]
    assert t["2.1"]["es"] == t["2.2"]["es"] == t["2.3"]["es"]
    assert t["3.1"]["es"] == max(t[i]["ef"] for i in ("2.1", "2.2", "2.3"))


def test_bad_input():
    for args in (("nope", "2027-01-04"), ("general", ""), ("general", "04/01/2027")):
        with pytest.raises(ProjectError):
            build(args[0], "X", "X", args[1])


def test_indonesian_report_labels_but_not_user_text():
    data = build("general", "X", "Open High Plan", "2027-01-04", "id")
    text = to_markdown(report(data, "pmp", "id"))
    assert "| Bidang | Nilai |" in text and "PERLU DIKONFIRMASI" in text and "Open High Plan" in text
    assert "Suggested risk to assess" in text


def test_dashboard_and_forecast_before_the_project_starts():
    from generate_dashboard import page
    data = build("event", "X", "X", "2027-01-05")  # Tuesday, so the day before is a working day
    html = page([data])
    assert "Gray - Not Started" in html and "no status date" in html
    data["project"]["status_date"] = "2027-01-04"
    assert schedule(data, forecast=True)["tasks"]["1.1"]["es"] == 0
    data["tasks"][1]["progress"] = 10
    del data["project"]["status_date"]
    with pytest.raises(ProjectError):
        page([data])
