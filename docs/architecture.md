# Architecture notes

The prototype corrects the Assignment 2 architecture by preserving the topology of the course Decision Intelligence reference model rather than turning implementation stores and gates into peer pipeline stages.

**Canonical flow:** Data / Models / Knowledge / Rules -> Context + Rules Integration -> Option Framing -> Policy Engine -> Recommendation / Action / Escalation -> Authorized Decision Maker.

The Decision Review Workbench sits beneath Option Framing and Policy and supports review/override. Implementation details such as SQLite, report intake, version history, and audit are supporting mechanisms, not replacements for canonical stages.

## Project mapping

| Canonical element | Implemented mapping |
|---|---|
| Data, Models, Knowledge, Rules | SQLite source reports; approved fields; local TF-IDF model; versioned rules |
| Context + Rules Integration | `services.run_comparison` loads one open LOST record and eligible open FOUND snapshot |
| GenAI Option Framing Service | `matching.frame_candidates` produces candidate options plus SUPPORT/CONFLICT/UNKNOWN evidence |
| Policy Engine | `policy.py` validates role, state, freshness, escalation and release requirements |
| Decision Review Workbench | browser UI + review endpoints show originals, evidence, status, and staff actions |
| Authorized Decision Maker | demo staff/supervisor actors; release only after independent VERIFIED event |

The implemented local model is not claimed to be a generative model. It fulfills the bounded AI-assisted option-framing responsibility while keeping the service boundary replaceable and testable.
