# AI-Assisted Lost-and-Found Matching System

A bounded CEN 4010 prototype that compares one open lost-item report with eligible open found-item reports and presents **unconfirmed, source-traceable candidates** for staff review. It is decision support only: the matching service cannot determine ownership or release property.

> **Status:** runnable local prototype using synthetic data. No external API key is required.

## Why this project exists

Lost-and-found staff often compare manually entered descriptions that use different wording or omit details. The prototype reduces comparison effort while keeping supporting, conflicting, and unknown evidence visible. Human staff retain authority over clarification, rejection, escalation, ownership verification, and release.

## Architecture

The implementation follows the course **Decision Intelligence Agentic AI Pipeline**:

1. **Context + Rules Integration** loads one open lost report, eligible open found records, approved fields, and versioned rules.
2. **Option Framing Service** uses a local TF-IDF semantic model plus structured-field comparison to produce candidate options and labeled evidence.
3. **Policy Engine** validates provenance, freshness, role, and state transitions.
4. **Decision Review Workbench** shows original evidence beside AI-assisted interpretation and collects staff actions.
5. **Authorized Decision Maker** remains a staff or supervisor role. A separate human VERIFIED event is required before release.

See `docs/architecture.md` and `docs/diagrams/`.

## Implemented controls

- synthetic demo data only;
- original report versions retained after corrections;
- source IDs and per-field evidence on every candidate;
- candidate states remain unconfirmed;
- staff/supervisor demo-role checks are enforced server-side;
- stale comparisons are blocked after source edits;
- escalation requires a reason and supervisor resolution;
- release is denied until a separate human ownership-verification event records `VERIFIED`;
- audit events record important allowed and denied actions;
- model/rules versions are recorded per comparison.

The demo identity switch is **not production authentication**. It exists so the authorization boundary can be demonstrated and tested without an identity provider.

## Quick start

Prerequisites: Python 3.11+.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\\Scripts\\activate
python -m pip install -r requirements.txt
python scripts/reset_demo.py
python scripts/run_demo.py
```

Open <http://127.0.0.1:8000>.

### Suggested demonstration path

1. Stay signed in as `staff1`.
2. Select `L-014` and run a comparison.
3. Inspect candidate `F-092`: description is supportive, gray/silver color is explicitly ambiguous, and missing brand remains unknown.
4. Try **Attempt human release** immediately: policy denies it.
5. Record **Accepted for Verification**.
6. Try release again: still denied because no separate verification exists.
7. Record the **VERIFIED** event using the demo checklist.
8. Attempt release again: it is now permitted as a human staff action and is added to the audit trail.
9. Switch to `viewer1` to demonstrate unauthorized API/action denial.

## Tests

```bash
pytest
```

The suite covers the Assignment 1/2 scenarios and requirement controls, including semantic match, visible conflict, sparse input, deterministic ordering, authorization denial, escalation, stale-source blocking, release gating, history preservation, and a 1,000-record performance run.

To save validation output:

```bash
pytest -q | tee docs/evidence/pytest-results.txt
```

## API summary

- `POST /api/reports` - create a synthetic lost/found report
- `PATCH /api/reports/{id}` - versioned correction; marks dependent candidates stale
- `POST /api/comparisons` - run bounded comparison
- `GET /api/comparisons/{run_id}` - retrieve source-aware candidates/evidence
- `POST /api/candidates/{id}/review` - record permitted human review transition
- `POST /api/candidates/{id}/verify` - record a separate ownership-verification result
- `POST /api/candidates/{id}/release` - human release request; policy-gated
- `GET /api/reports/{id}/history` - version history
- `GET /api/audit` - recent audit events

For API calls, use `X-Demo-User: staff1`, `supervisor1`, or `viewer1`.

## Data and AI behavior

The repository ships only synthetic examples. The local option-framing model is a deterministic TF-IDF text similarity model combined with explicit field rules. This choice makes the prototype runnable and regression-testable without credentials. The architecture keeps the model behind a replaceable service boundary; changing the model or rules requires a new configuration version and regression rerun.

The relative score is **not a probability of ownership**. It only orders candidates for review.

## Known limitations

- no staff-side field study or production deployment;
- demo role selection is not real authentication;
- no photo/image matching;
- no claimant messaging or external system integration;
- no production retention policy or sensitive-item policy;
- local TF-IDF semantics are intentionally modest and may miss paraphrases;
- the prototype simulates an authorized release state change but does not control physical property.

## Repository structure

```text
app/                 FastAPI web/API implementation
  main.py            routes and review workbench
  matching.py        bounded semantic + structured comparison
  policy.py          state/role/human-authority rules
  db.py              SQLite schema, version history, audit store
  services.py        end-to-end orchestration
  templates/         human review UI
  static/            UI styling
data/                 runtime SQLite database (ignored)
docs/                 architecture, diagrams, validation evidence
tests/                unit/integration/requirements tests
scripts/              local demo/reset helpers
.github/workflows/    CI test workflow
```

## Course traceability

The stable requirement IDs from Assignments 1 and 2 are retained. See `docs/requirements-traceability.md` for implemented evidence and `docs/validation.md` for observed results.

## AI-assisted development record

AI was used to propose code structure, tests, diagrams, and documentation. Generated candidates were reviewed against the course requirements, executed locally, and revised when tests or architecture checks failed. The repository does not treat AI output as authoritative ownership evidence or as permission to release property.

## License

MIT. See `LICENSE`.
