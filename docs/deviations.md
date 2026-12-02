# Deviations log

Every bug, fix, method change, and correction, with an ID and the commit that records it.
Deviations from the pre-registered protocol (`docs/protocol.md`, tag `protocol-v1`) are logged here
**before** the changed analysis is run.

| ID | Date | Type | What happened | Resolution | Commit |
|---|---|---|---|---|---|
| D-001 | 2026-12-01 | environment | The gcloud default project `switchback-ga-123456` does not exist for the active account; the first alternative (`aiengineer-516423`) has billing linked, so it is not a BigQuery sandbox. | Owner is creating a new project with no billing account (R-002). Spikes refuse to run anything else if DML is not rejected. | phase-0 |
