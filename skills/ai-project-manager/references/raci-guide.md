# RACI

- **R** Responsible: does the work. At least one per activity.
- **A** Accountable: owns the outcome and approves it. Exactly one per activity.
- **C** Consulted: gives input before the work or decision (two-way).
- **I** Informed: told afterwards (one-way).

`RA` is allowed when one role does both.

Check: no activity without R; none with zero or several A; consultations and communications not missing; one role not Accountable for so much that it becomes a bottleneck (review any role holding more than about 60% of A, and tell the user rather than reassigning).

Draft roles from the documents and mark the matrix as a recommendation until the user confirms. The user can change any cell: edit `raci` in the JSON, re-run validation and re-export. Template: `templates/raci-template.csv`. The Excel export contains live check formulas.
