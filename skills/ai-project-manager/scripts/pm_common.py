"""Shared loading, calendar and output helpers. Standard library only."""
import csv
import hashlib
import json
import os
import sys
from datetime import date, timedelta


class ProjectError(Exception):
    """Input is missing or invalid. The message is meant for the user."""


def load(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            data = json.load(f)
    except FileNotFoundError:
        raise ProjectError(f"File not found: {path}")
    except json.JSONDecodeError as e:
        raise ProjectError(f"{path} is not valid JSON: line {e.lineno}, {e.msg}")
    if not isinstance(data, dict) or not isinstance(data.get("project"), dict):
        raise ProjectError("Project file needs a top-level 'project' object. See references/data-model.md.")
    for key in ("tasks", "resources", "risks", "assumptions", "issues", "dependencies", "change_requests",
                "facts", "vendors", "quality_checks", "audit_events"):
        if not isinstance(data.setdefault(key, []), list) or any(not isinstance(x, dict) for x in data[key]):
            raise ProjectError(f"'{key}' must be a list of objects.")
    return data


def load_profiles():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "templates", "industries.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def parse_date(value, field="date"):
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except (ValueError, TypeError):
        raise ProjectError(f"{field}: '{value}' is not a YYYY-MM-DD date.")


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def leaves(data):
    """Schedulable records: tasks and milestones, not summary rows."""
    return [t for t in data["tasks"] if t.get("type", "task") != "summary"]


class Calendar:
    def __init__(self, data):
        cal = data.get("calendar") or {}
        days = cal.get("working_days")
        if not days or any(d not in range(7) for d in days):
            raise ProjectError("calendar.working_days is required (0=Monday ... 6=Sunday).")
        self.days = set(days)
        self.holidays = {parse_date(h, "holiday") for h in cal.get("holidays", [])}
        self.start = parse_date(data["project"].get("start_date"), "project.start_date")
        if not self.start:
            raise ProjectError("project.start_date is missing. A schedule cannot be dated without it.")
        self._dates = []
        self._next = self.start

    def is_working(self, d):
        return d.weekday() in self.days and d not in self.holidays

    def date(self, index):
        """Date of the index-th working day (0 = first working day on or after start)."""
        while len(self._dates) <= index:
            if self.is_working(self._next):
                self._dates.append(self._next)
            self._next += timedelta(1)
            if (self._next - self.start).days > 36500:
                raise ProjectError("Schedule runs past 100 years. Check durations and holidays.")
        return self._dates[index]

    def index(self, d):
        """Number of working days before d (so a working day d has date(index(d)) == d)."""
        n = 0
        while self.date(n) < d:
            n += 1
        return n

    def elapsed(self, d):
        """Working days from project start up to and including d (0 when d is before the start)."""
        return self.index(d) + (1 if d >= self.start and self.is_working(d) else 0)


def baseline_digest(baseline):
    body = json.dumps(baseline.get("tasks", {}), sort_keys=True)
    return hashlib.sha256(body.encode()).hexdigest()[:16]


def safe_cell(value):
    """Stop text from uploaded documents being executed as a spreadsheet formula."""
    if isinstance(value, str) and value.lstrip()[:1] in ("=", "+", "-", "@"):
        return "'" + value
    return value


def write_csv(path, rows, fields):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: safe_cell(flat(r.get(k))) for k in fields})


def flat(v):
    if v is None:
        return ""
    if isinstance(v, list):
        return "; ".join(str(flat(x)) for x in v)
    if isinstance(v, dict):
        return json.dumps(v, ensure_ascii=False)
    return v


def run(main):
    """Turn expected errors into a clear message and exit code 2."""
    try:
        sys.exit(main() or 0)
    except ProjectError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(2)
