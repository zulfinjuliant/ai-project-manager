# AI Project Manager

Transform Project Documents into an Intelligent Project Management System.

An agent skill (`SKILL.md`) that turns project documents into a structured, traceable project file and produces charters, WBS, schedules, Gantt charts, RACI, RAID, budget and earned value analysis, dashboards and reports. English and Indonesian.

**Users:** project and programme managers, PMOs, and team leads in any field. Starter profiles: general, software and IT, construction, telecom, manufacturing, events, marketing, healthcare services, education and training, government procurement, energy and mining, research, operations change and relocation.

**Capabilities:** document analysis with source tracing; validation; CPM with FS, SS, FF, SF, lag, calendars and forecast; Gantt (Excel and interactive HTML; week, month, quarter, year); resource load; RACI; RAID and heatmap; EVM; weighted progress; what-if scenarios; change control and audit trail; agile velocity and burndown; portfolio dashboard; 16 report types; DOCX, PDF, XLSX, CSV, JSON, Markdown.

## Limitations
- Nothing is stored between conversations. Keep the project JSON and upload it again.
- Warnings are rule-based. No statistical prediction, no validated accuracy.
- CPM does not level resources.
- PV spreads each task budget evenly over its duration.
- One working calendar per project.
- Indonesian reports translate titles, headings, table headers and status words. Generated sentences, dashboard, Gantt and Excel stay in English. Claude can translate on request.
- Industry profiles are generic starting points, not standards. Durations are placeholders; applicable regulations must be confirmed by a qualified person.
- Risk and project closure reports are data-driven drafts that need narrative and sign-off.
- No connector, MCP server or `.mpp` support is included.
- The audit trail and baseline check live in an editable file; they are not tamper-proof.

## Requirements
Python 3.9 or later. Optional: `openpyxl` (Excel), `python-docx` (Word), `reportlab` (PDF). `pytest` for tests.

## Install as a plugin
1. In Claude.ai go to Customize > Plugins > Add > Upload plugin.
2. Select `ai-project-manager-plugin.zip`.
3. In Cowork and Claude Code, commands run as `/ai-project-manager:project-create` and so on. In chat they load as skills.

Install either the plugin or the standalone skill, not both. Script and test paths below are relative to `skills/ai-project-manager/`. For other agents, see `skills/ai-project-manager/references/platforms.md`.

## Data
The plugin includes no connector and sends nothing to an external service.

## Use
Upload your documents and say: "Analyze these project documents and create a complete project plan."

Other examples:
- "Show me all delayed activities."
- "Which milestone is most likely to be delayed?"
- "Compare actual progress against the baseline."
- "Identify all activities without responsible owners."
- "Generate the weekly project management report."
- "Prepare a steering committee presentation."
- "Simulate what happens if the vendor delivery is delayed by two weeks."
- "Generate a recovery plan for the delayed project."
- "/project-health", "/critical-path", "/budget-analysis" (typed as ordinary text)
- "Run the telecom demo."
- "Buatkan laporan mingguan proyek ini."

## Start a project in your field
```
python scripts/new_project.py --list
python scripts/new_project.py --industry construction --lang id --id PRJ-001 --name "Gudang Baru" --start 2027-01-04 --out project.json
```

## Run the demo yourself
```
cd ai-project-manager
D=templates/telecom-demo-project.json
python scripts/validate_project_data.py $D
python scripts/calculate_cpm.py $D --forecast
python scripts/calculate_evm.py $D
python scripts/simulate_scenario.py $D
python scripts/generate_gantt.py $D --out out
python scripts/generate_dashboard.py $D --out out
python scripts/generate_reports.py $D --report all --format md,docx,pdf,xlsx,csv,json --out out
```
All demo values are simulated (DEMO DATA).

## Test
```
python -m pytest -q tests
```

## Update
Edit the files, run the tests, raise `version` in `.claude-plugin/plugin.json`, zip and upload again.

Integration design: `skills/ai-project-manager/references/integrations.md`.
