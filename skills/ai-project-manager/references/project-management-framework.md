# Framework

Ask which methodology the user follows. Do not impose one. If undecided, recommend one with a reason.

| Methodology | Emphasis |
|---|---|
| PMBOK-based | Integrated planning, baselines, monitoring and control |
| Waterfall | Sequential phases, phase-gate reviews, formal change control, deliverable acceptance |
| PRINCE2 | Business justification, defined roles, stage boundaries, management by exception with agreed tolerances |
| Agile, Scrum, Kanban | See agile-scrum-guide.md |
| Hybrid | Governance, budget and milestones on a baseline; delivery in iterations or waves |

Phase gate: list entry criteria, evidence, open items and the decision (go, conditional go, stop) with the decision maker. Record only decisions the user reports.

## Change control
Submitted, Under Review, then Approved, Rejected or Deferred, then Implemented. Assess scope, schedule, budget, resource and risk impact before asking for a decision; use `simulate_scenario.py` for schedule effect. Only an Approved change may alter the baseline: `manage_project.py baseline --change-request CR-ID --approved-by NAME`.

## Quality
For each deliverable: requirement, acceptance criteria, test plan, inspection result, defects, non-conformance, corrective action, verification, sign-off. An acceptance checklist lists each criterion with Pass, Fail or Not tested. Do not mark a sign-off without the signer.

## Procurement
Track contract, purchase order, scope of supply, responsibilities, SLA, delivery dates, performance, payment milestones and contract risks. A delivery is flagged when its forecast is after its due date, or the due date has passed without an actual.

## Communication
Plan: stakeholders, purpose, channel, frequency, report owner, meetings, escalation contacts.
- Agenda: objective, items with owner and time, decisions needed.
- Minutes: attendees as given, decisions, actions with owner and date. Do not add attendees or decisions that were not stated.
- Stakeholder update and announcement: status, what changed, what is needed, next date. Draft only; the user sends.
