# Planning guidance (PMBOK-based)

This is practical guidance in general PMBOK style, not a reproduction of the standard. Follow the edition and templates the organisation has adopted.

## Charter
Authorises the project. Keep it high level. Include title, ID, sponsor, manager, business case, objectives (measurable), scope, out of scope, deliverables, requirements, constraints, assumptions, stakeholders, preliminary risks, success criteria, approvals. Template: `templates/project-charter-template.md`.

## WBS
- Level 1 is the project (the `project` record). Level 2: phases (`1`, `2`). Level 3: work packages (`1.1`). Level 4: activities (`1.1.1`) where useful.
- The WBS covers all of the scope and nothing outside it. Every major deliverable maps to work packages and tasks.
- A work package is small enough to estimate and assign. As a rule of thumb, keep activities within one or two reporting periods.
- Each activity needs name, description, deliverable, owner, duration, dependency, priority, status and acceptance criteria.

## Estimating
Prefer the team's estimates and historical data. Mark your own estimates as recommendations with the basis. For uncertain items use three points: (optimistic + 4 x likely + pessimistic) / 6.

## Scheduling
Every activity except the first needs a predecessor, and every activity except the last needs a successor; otherwise float is meaningless. Prefer FS. Use SS and FF for overlapping work and add both when the successor must not finish before the predecessor. State schedule assumptions with the schedule.

CPM here ignores resource limits. After CPM, check overallocation and tell the user if levelling would move dates.
