# Earned value

| Metric | Formula |
|---|---|
| BAC | Sum of baseline work budgets (contingency excluded) |
| PV | Budget scheduled to be done by the status date |
| EV | Budget x actual progress |
| AC | Cost incurred to the status date |
| CV | EV - AC |
| SV | EV - PV |
| CPI | EV / AC |
| SPI | EV / PV |
| EAC | `cpi`: BAC / CPI. `atypical`: AC + (BAC - EV). `composite`: AC + (BAC - EV) / (CPI x SPI) |
| ETC | EAC - AC |
| VAC | BAC - EAC |

A zero or missing denominator, or missing actual cost on a started task, gives `null` ("not available") with a warning.

PV assumes budget is spread evenly over each task's baseline working days. Lumpy costs such as equipment delivery can distort PV and SPI; say so when material. SPI tends to 1.0 near completion even for late projects, so read it with milestone slip.

AC is recorded data. EAC, ETC and VAC are forecasts. Never present a forecast as spend.

Independent check: BAC 1000, PV 500, EV 400, AC 500 gives CV -100, SV -100, CPI 0.8, SPI 0.8, EAC 1250, ETC 750, VAC -250.

Overall progress is weighted by `project.progress_weighting` (budget, effort hours, or agreed `weight`), never a plain average of task percentages.
