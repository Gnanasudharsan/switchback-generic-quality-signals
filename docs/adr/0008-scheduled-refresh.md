# ADR 0008: Scheduled refresh = weekly keep-alive and freshness check; data rebuild stays local

- Status: accepted (owner chose Workload Identity Federation on 2026-12-20, R-051); the
  keep-alive design is pending owner review as U-50
- Date: 2026-12-20
- Evidence: sandbox spike on a scratch dataset (2026-12-20): `ALTER TABLE ... SET OPTIONS
  (expiration_timestamp = ...)` succeeded at 30 and 59 days ahead; at 61 days it returned 403
  "Table expiration time must be less than 60 days while in sandbox mode". The scratch dataset was
  dropped after the test.

## Context
Phase 9 asks for a scheduled refresh of the public regulatory data, from GitHub Actions with
Workload Identity Federation (WIF) if feasible. A full rebuild cannot run unattended in CI:

- Two sources are files the owner saves by hand (FDA import alerts, FDA inspections; D-008).
- Firm resolution (`switchback resolve-firms`) reads the staged files of every source from the
  local `data/` directory (4.3 GB), not from BigQuery.
- Warning-letter text extraction used a local model; new letters would need a new, evaluated run.
- A partial reload (for example recalls only) would mix snapshot dates across sources and leave
  new firms unresolved, which the model assertions would reject.

The sandbox's real operational risk is expiry: every table disappears 60 days after its last
load, and the Looker Studio report and any rebuild depend on them.

## Decision
A weekly workflow (`.github/workflows/refresh.yml`, Mondays 06:17 UTC, plus manual dispatch)
runs `switchback refresh-check`, which:

1. **Keeps tables alive.** For every table in the `raw_*` and `sb_*` datasets (except the Phase 0
   scratch dataset `sb_spike`), it sets the expiry to 59 days from now with `ALTER TABLE ... SET
   OPTIONS`, one script job per dataset. It reads no data and changes no rows. Views (the
   assertion views) and BigQuery ML models are not touched; `make models` and `make backtest`
   recreate them.
2. **Checks freshness.** It reads openFDA's public download index (one HTTPS request, no key) and
   compares the export dates of recalls, the NDC directory and FAERS with the snapshot in
   `results/ingest_summary.json`. Newer upstream data is reported in the job summary, not loaded.
3. Fails if any kept table still expires within 14 days, so GitHub emails the owner.

Authentication is WIF (`infra/wif/setup.sh`): a pool `github`, an OIDC provider that accepts only
this repository (by numeric id) on `refs/heads/main`, and a service account with a custom role
`switchbackKeepAlive` (`bigquery.datasets.get`, `tables.list`, `tables.get`, `tables.update`,
`jobs.create`). The role has no `bigquery.tables.getData`, so the job cannot read table contents.
No service-account key exists. No secret is stored in GitHub; the workflow uses three repository
variables (provider name, service-account email, project id), which are identifiers.

Loading new public data stays a local step (`docs/runbook.md`), after which `make export` and a
commit update the site; Vercel rebuilds the site on that commit. CI never commits: commits are
made only under the owner's identity.

## Consequences
- Tables no longer expire while the workflow runs; the snapshot gets older instead, and the job
  summary says how much newer the public data is. "Fully re-runnable" still holds: every table can
  be rebuilt from scratch with the runbook.
- If the workflow is disabled (GitHub disables scheduled workflows after 60 days without repository
  activity), expiry resumes and `make check-expiry` is again the safeguard.
- The Looker Studio extract no longer has to beat an expiry date, but it is still refreshed by hand
  after a local rebuild so the report shows a dated snapshot.
- To remove the setup: delete the provider, the pool, the service account and the custom role
  (owner action; deleting cloud resources needs the owner's approval).
