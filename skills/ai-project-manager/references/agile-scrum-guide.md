# Agile, Scrum, Kanban, hybrid

## Data
```json
"backlog": [{"id": "US-1", "epic": "EP-1", "story": "As a ..., I want ..., so that ...",
             "acceptance_criteria": "...", "points": 5, "priority": 1, "sprint": "S1", "status": "Done"}],
"sprints": [{"id": "S1", "goal": "...", "start": "2026-03-02", "end": "2026-03-13",
             "status": "Closed", "retrospective": {"keep": [], "change": [], "actions": []}}]
```

`python scripts/agile_metrics.py project.json` returns velocity (mean of the last three closed sprints), remaining points and burndown data. Draw the burndown with the available chart tool.

## Scrum
- Sprint planning: goal, capacity, selected stories. The team commits; you propose.
- Sprint backlog: stories whose `sprint` is the current one.
- Only stories meeting the definition of done count toward velocity.
- Retrospective: keep, change, actions with owners.
- Story points are relative and team-specific. Do not convert them to hours or compare teams.

## Kanban
Columns with WIP limits; track cycle time, throughput and aging items. Use `status` for the column.

## Hybrid
Keep charter, budget, milestones and change control at project level. Plan iterative work as sprints inside a phase, and give each release a milestone in the schedule so that slips show.
