#!/usr/bin/env python3
"""Velocity and burndown from the 'sprints' and 'backlog' lists in a project file."""
import argparse
import json

from pm_common import ProjectError, load, number, run


def metrics(data):
    backlog = data.get("backlog", [])
    sprints = data.get("sprints", [])
    for s in backlog:
        if s.get("points") is not None and (not number(s["points"]) or s["points"] < 0):
            raise ProjectError(f"Backlog item {s.get('id')}: points must be a non-negative number.")
    closed = [s for s in sprints if s.get("status") == "Closed"]
    done = [sum(i.get("points") or 0 for i in backlog if i.get("sprint") == s["id"] and i.get("status") == "Done")
            for s in closed]
    total = sum(i.get("points") or 0 for i in backlog)
    remaining, burndown = total, [{"sprint": "Start", "remaining": total}]
    for s, points in zip(closed, done):
        remaining -= points
        burndown.append({"sprint": s["id"], "completed": points, "remaining": remaining})
    velocity = sum(done[-3:]) / len(done[-3:]) if done else None
    return {"total_points": total, "remaining_points": remaining, "velocity_last_3": velocity,
            "sprints_left_estimate": None if not velocity else remaining / velocity,
            "unestimated": [i.get("id") for i in backlog if i.get("points") is None], "burndown": burndown,
            "note": "Estimate from recent velocity; not a commitment. Uses current backlog size."}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("project")
    print(json.dumps(metrics(load(ap.parse_args().project)), indent=2))


if __name__ == "__main__":
    run(main)
