# Industry profiles

Data: `templates/industries.json`. Each profile has a suggested methodology, roles, phases with tasks, risks, KPIs and quality checks in English and Indonesian.

| Key | Field |
|---|---|
| general | Any project |
| software | Software and IT |
| construction | Construction |
| telecom | Telecommunications |
| manufacturing | Manufacturing and product introduction |
| event | Events |
| marketing | Marketing campaigns |
| healthcare | Healthcare service implementation |
| education | Education and training |
| government | Government procurement (Indonesian terms in the `id` version) |
| energy-mining | Energy and mining |
| research | Research and development |
| relocation | Operations change and office relocation |

## Use
Profiles are generic starting points written for this skill, not industry standards or regulatory checklists. Confirm every duration, role, dependency and risk with the team. Risks, KPIs and checks arrive as suggestions without scores; add a risk to the register only after the user agrees its probability, impact and owner.

## Adding a profile
Copy an entry in `industries.json`. A task is `[name_en, name_id, working_days, role_key, deliverable_en, deliverable_id, parallel]`; `parallel: true` starts it together with the task before it. Run `python -m pytest -q tests`.
