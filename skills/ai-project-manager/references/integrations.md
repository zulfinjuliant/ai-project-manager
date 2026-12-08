# Optional integrations

The skill ships no MCP server, API client or credentials. It uses connectors only when the user has connected them and their tools are visible. Check the tool list; do not assume a capability.

## Architecture
Project JSON (source for planning) <-> Claude + this skill <-> connector or MCP tools <-> external system.

`generate_reports.py P --report none --format json` writes an `Integration-Payload` file with `dry_run: true` and `authorized: false`. It is a neutral hand-over format, not any vendor's API schema.

## Systems
| System | Without a connector |
|---|---|
| Jira, Asana, Trello, Linear, Notion | Exchange CSV exports and imports |
| Microsoft Project | Export from Project to Excel or CSV and import; `.mpp` files are not read or written |
| Microsoft Excel, Google Sheets | Upload or download the XLSX or CSV |
| Slack, Microsoft Teams | Draft the message for the user to post |

CSV from another tool usually needs column mapping to `templates/wbs-template.csv` before `manage_project.py import-csv`.

## Connector requirements
Read scope for import and status; write scope only when the user wants updates. The user authenticates in the product; never ask for tokens in chat.

## Permission model
1. Reading: when the user asks for it.
2. Writing, creating, assigning, posting: show the exact changes (system, records, old and new values) and wait for approval of that batch.
3. Deleting: separate, explicit approval.
4. An approval covers only what was shown. After writing, report per record what succeeded or failed.

## Synchronisation design
- Map records by `external_key` (`{project id}:{WBS id}`); store the external ID after creation to avoid duplicates.
- Decide ownership per field (for example, status from the tracker, baseline dates from the project file).
- Compare before writing. On a conflict, show both and ask.
- Imported progress does not change the baseline.
- Log each sync in `audit_events`.
