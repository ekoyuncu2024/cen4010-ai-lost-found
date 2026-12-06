# Requirements traceability

| Requirement | Implemented evidence |
|---|---|
| FR-01 / FR-02 | `POST /api/reports`, required category/description validation, report version 1 |
| FR-03 | `report_versions` preserves original snapshots; candidate evidence stored separately |
| FR-04 | comparison uses one open LOST report and only OPEN FOUND reports, category boundary before scoring |
| FR-05 | candidate response/UI includes both report IDs and SUPPORT/CONFLICT/UNKNOWN evidence |
| FR-06 | score-descending deterministic ranking with found-report ID tie breaker |
| FR-07 | missing values become UNKNOWN; no fabricated value is inserted |
| FR-08 | review API records Needs Information, Reject, Accepted for Verification, or Escalated |
| FR-09 | versioned `PATCH /api/reports/{id}` retains prior snapshots and marks candidates STALE |
| FR-10 | release gate requires human role + Accepted for Verification + separate VERIFIED event |
| FR-11 | Escalation requires reason; only supervisor can resolve an Escalated candidate |
| FR-12 | report and candidate lifecycle states persist in SQLite and event history |
| NFR-01 | automated 1,000-found-record benchmark test; observed result recorded in `docs/evidence/benchmark.json` |
| NFR-02 | repository demo fixtures are explicitly synthetic; production private data is out of scope |
| NFR-03 | server-side demo role checks on full record/actions; viewer is denied |
| NFR-04 | every evidence entry stores candidate/report source linkage and field name |
| NFR-05 | candidate outputs always expose review status |
| NFR-06 | UI separates original report, AI-assisted evidence, conflicts, and staff actions |
| NFR-07 | no model/service method can directly bypass the human release gate |
| NFR-08 | matcher reads only `APPROVED_FIELDS`; generated interpretation is separate from source records |
| NFR-09 | rules/model versions stored per run and shown in UI/audit |
| NFR-10 | invalid/stale/unauthorized operations return explicit errors or denials |
| NFR-11 | consequential allowed/denied actions are written to `audit_events` |
| NFR-12 | original/current source report values remain queryable and visible beside candidates |
