# RAID and risk

- Risk: may happen. Issue: has happened. Assumption: taken as true until validated. Dependency: something the project needs from inside or outside.
- Write risks as cause, event, effect.
- Score = probability x impact. Default scale 1-5, High from 10, Critical from 17. Configure with `project.risk_config`: `{"scale": 5, "high": 10, "critical": 17}`. Agree definitions for each level with the user.
- Every risk has an owner, mitigation, contingency and status.
- Responses: avoid, reduce, transfer, accept.
- Escalate: Critical risks, overdue High or Critical issues, critical milestones forecast late, external dependencies at risk.

## Warning types
| Type | Meaning |
|---|---|
| Rule-based warning | A threshold in `analyze_risks.py` was crossed. Evidence is shown. |
| AI assessment | Your judgement from context. Label it and give the reason. |
| Statistical prediction | Not provided. It needs historical outcomes and validation. |

Rules: task 15 or more points behind planned progress; unachieved milestone forecast after baseline; blocked task; vendor delivery late or forecast late; CPI below 0.95; resource over capacity.

Do not state a probability or accuracy that was not measured.
