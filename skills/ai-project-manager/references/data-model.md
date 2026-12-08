# Project data model

One JSON file per project. Dates are `YYYY-MM-DD`. Durations and lags are whole working days. IDs are unique within each list.

| Key | Entity | Main fields |
|---|---|---|
| `project` | Project | id, name, start_date, end_date, status_date, version, sponsor, manager, methodology, language, currency, data_label, objectives, scope, out_of_scope, business_case, requirements, constraints, success_criteria, approvals, progress_weighting (`budget`, `effort`, `weight`), risk_config, health_thresholds |
| `project` (from a profile) | Suggestions | industry, suggested_risks, suggested_kpis, suggested_quality_checks (listed as information gaps until confirmed) |
| `calendar` | Working calendar | working_days (0 = Monday), holidays |
| `documents`, `facts` | ProjectDocuments, traceability | see document-intelligence.md |
| `tasks` | Tasks, Milestones, Deliverables | id (WBS number), parent, type (`summary`, `task`, `milestone`), name, description, deliverable, owner (resource id), duration, predecessors[{id, type FS/SS/FF/SF, lag}], start_no_earlier, priority, status, progress 0-100, actual_start, actual_finish, remaining_duration, budget, actual_cost, cost_breakdown, weight, assignments[{resource, allocation, planned_hours, actual_hours}], required_skills, acceptance_criteria, blocker, origin, source |
| `milestone_sequence` | Intended milestone order | list of task ids |
| `resources` | Resources | id, name, department, role, skills, capacity_pct (100 = one person), availability |
| `raci` | RACIAssignments | {task id: {resource or role: "R", "A", "RA", "C", "I"}} |
| `risks` | Risks | id, description, category, probability, impact, owner, mitigation, contingency, status |
| `assumptions` | Assumptions | id, description, owner, due_date, status |
| `issues` | Issues | id, description, severity, impact, owner, due_date, resolution_plan, status |
| `dependencies` | Dependency register | id, description, scope (Internal/External), owner, required_date, impact, status |
| `change_requests` | ChangeRequests | id, requestor, description, justification, scope_impact, schedule_impact, budget_impact, resource_impact, risk_impact, requested_date, status, approval_owner, approved_by, approved_on, implementation_status |
| `budget` | Budgets | initial, total, contingency (task budgets plus contingency equal total) |
| `tasks[].actual_cost` | ActualCosts | cumulative cost to the status date |
| `baseline`, `baseline_history` | ProjectVersions | version, approved_by, approved_on, change_request, tasks{id: start, finish, budget}, digest |
| `quality_checks` | QualityChecks | id, deliverable, requirement, test_plan, check, result, defects, non_conformance, corrective_action, verification, signoff |
| `vendors` | Vendors | id, name, contract_id, contract_value, purchase_order, scope_of_supply, responsibilities, sla, performance, payment_milestones, risks, deliveries[{item, due, forecast, actual}] |
| `stakeholders`, `communications` | Stakeholders, plan | name, role, interest; audience, purpose, channel, frequency, owner, escalation |
| `meetings`, `action_items` | Meetings, ActionItems | id, date, title, decisions; id, meeting, description, owner, due_date, status |
| `snapshots` | Progress history | date, actual_pct |
| `reports` | Reports issued | id, type, date, file |
| `lessons` | Lessons learned | area, observation, recommendation, by |
| `backlog`, `sprints` | Agile | see agile-scrum-guide.md |
| `audit_events` | AuditEvents | id, at, by, action, detail (written by manage_project.py) |
| `scenarios` | What-if definitions | id, name, changes[{task, add_working_days or add_calendar_days, add_cost}], assumptions, actual_cost_over_planned_pct, resource_impact, risk_exposure, actions, escalation |

Record updates through `manage_project.py` where it has a command, so that history is kept. It writes a new file with `--out` and increases `project.version`.

Persistence: nothing is saved between conversations. Download the JSON and upload it next time. The audit trail is a record in an editable file, not tamper-proof storage. The baseline digest detects accidental or silent edits, not deliberate forgery.
