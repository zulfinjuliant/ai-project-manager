# Reporting standards

Every report carries: reporting date, project name and ID, data freshness (status date), baseline version, assumptions, information gaps. The generator adds these.

Order for readers: status and reasons, decisions needed, then evidence.

| Colour | Label |
|---|---|
| Green | On Track |
| Amber | At Risk |
| Red | Critical or Delayed |
| Blue | In Progress |
| Gray | Not Started |
| Dark gray | Completed |

Always print the label with the colour.

Health: Amber when CPI or SPI is below 0.95, a value is unavailable, or escalations exist. Red when an index is below 0.85 or forecast finish passes the end date. Change the index thresholds with `project.health_thresholds`.

File names: `{ProjectID}_{Report}_{status date}_v{version}.{ext}`.

The scripts produce data-driven drafts. Add narrative (what happened, why, what next) from user input, labelled as your assessment, and check it against the tables. Template for manual reports: `templates/project-report-template.md`.
