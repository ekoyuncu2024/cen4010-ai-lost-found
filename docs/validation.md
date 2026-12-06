# Validation plan and evidence

The test suite operationalizes the Assignment 2 validation matrix. Results in `docs/evidence/` are generated from the implementation rather than copied from the design document.

| ID | Condition | Automated evidence |
|---|---|---|
| T01 / S1 | semantic wording difference | F-092 appears for L-014 with source-aware description support |
| T02 / S2 | conflicting brand | brand is `CONFLICT`; originals remain unchanged |
| T03 / S3 | sparse report | absent date/location remain `UNKNOWN`; no fabricated value |
| T04 / S4 | multiple similar items | candidates are ordered deterministically; no auto-selection |
| T05 / S5 | dispute/escalation | escalation requires note; supervisor required to resolve |
| T06 | unauthorized access | viewer cannot compare or read audit |
| T07 | failure/exception | invalid/stale operations return explicit error; no silent approval |
| T08 | 1,000 found reports | performance test and benchmark JSON |
| T09 | correction/history | prior version preserved; dependent candidate becomes STALE |
| T10 | release | release denied before Accepted + VERIFIED; then explicit staff action permitted |
| T11 | freshness | staff review of stale candidate returns conflict and requires rerun |
