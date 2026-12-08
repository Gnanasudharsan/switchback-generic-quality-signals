# Deviations log

Every bug, fix, method change, and correction, with an ID and the commit that records it.
Deviations from the pre-registered protocol (`docs/protocol.md`, tag `protocol-v1`) are logged here
**before** the changed analysis is run.

| ID | Date | Type | What happened | Resolution | Commit |
|---|---|---|---|---|---|
| D-001 | 2026-12-01 | environment | The gcloud default project `switchback-ga-123456` does not exist for the active account. The first alternative (`aiengineer-516423`) has billing linked, so it is not a BigQuery sandbox. | Owner created `switchback-sbx-12012012` with no billing account (R-002). Billing was verified off before any query. The spikes refuse to run anything else if DML is not rejected. | phase-0 |
| D-002 | 2026-12-07 | tooling | The `bq` CLI hung on first use (interactive first-run setup) during a read-only check. | All automation uses the `google-cloud-bigquery` Python client; `bq` is not a dependency of any `make` target. | phase-0 |
| D-003 | 2026-12-07 | environment | `gcloud auth application-default login` failed twice with "cloud-platform scope is required but not consented". | Succeeded with `--scopes=https://www.googleapis.com/auth/cloud-platform`. Documented in `docs/feasibility.md`. | phase-0 |
| D-004 | 2026-12-01 | security | The openFDA key, Gemini key and Hugging Face token were pasted into a chat session. | They were never used. The owner rotated all three, and new values were verified to differ (hash comparison, values never printed) before any API call. | phase-0 |
