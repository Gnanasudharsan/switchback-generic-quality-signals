# ADR 0008: Scheduled refresh = weekly read-only expiry and freshness check; data rebuild stays local

- Status: accepted (owner chose Workload Identity Federation on 2026-12-20, R-051); the
  read-only scope is pending owner review as U-50
- Date: 2026-12-20
- Evidence: D-038 (the rejected keep-alive design); workflow run
  https://github.com/Gnanasudharsan/switchback-generic-quality-signals/actions/workflows/refresh.yml

## Context
Phase 9 asks for a scheduled refresh of the public regulatory data, from GitHub Actions with
Workload Identity Federation (WIF) if feasible. A full rebuild cannot run unattended in CI:

- Two sources are files the owner saves by hand (FDA import alerts, FDA inspections; D-008).
- Firm resolution (`switchback resolve-firms`) reads the staged files of every source from the
  local `data/` directory (4.3 GB), not from BigQuery.
- Warning-letter text extraction used a local model; new letters would need a new, evaluated run.
- A partial reload (for example recalls only) would mix snapshot dates across sources and leave
  new firms unresolved, which the model assertions would reject.

The real operational risk is expiry: every sandbox table disappears 60 days after its last load.
A first design extended each table's expiry from CI with `ALTER TABLE ... SET OPTIONS`. The
sandbox accepted that on a brand-new table and on one existing table, then refused it on the
others even at 50 days ahead ("Table expiration time must be less than 60 days while in sandbox
mode"). The rule is undocumented, so that design was dropped (D-038).

## Decision
A weekly workflow (`.github/workflows/refresh.yml`, Mondays 06:17 UTC, plus manual dispatch)
runs `switchback refresh-check`, which is read-only:

1. **Expiry.** It lists every table in the `raw_*` and `sb_*` datasets (except the Phase 0 scratch
   dataset `sb_spike`) with its expiry, and fails when one expires within 14 days. GitHub then
   emails the owner, who runs the rebuild in `docs/runbook.md`.
2. **Freshness.** It reads openFDA's public download index (one HTTPS request, no key) and
   compares the export dates of recalls, the NDC directory and FAERS with the snapshot in
   `results/ingest_summary.json`. Newer upstream data is reported in the job summary, not loaded.
3. The report is uploaded as a workflow artifact (`refresh_check.json`, with provenance).

Authentication is WIF (`infra/wif/setup.sh`): a pool `github`, an OIDC provider that accepts only
this repository (by numeric id) on `refs/heads/main`, and a service account with a custom role
(id `switchbackKeepAlive`, kept from the first design because role ids cannot be renamed; title
"Switchback refresh check") holding `bigquery.datasets.get`, `bigquery.tables.list` and
`bigquery.tables.get` only. It cannot read table data, run queries, or change or delete
anything. No service-account key exists. No secret is stored in GitHub; the workflow uses three
repository variables (provider name, service-account email, project id), which are identifiers.

Loading new public data stays a local step (`docs/runbook.md`), after which `make export` and a
commit update the site; Vercel rebuilds the site on that commit. CI never commits: commits are made
only under the owner's identity.

## Consequences
- The "refresh" is a scheduled reminder plus a freshness report, not an automated reload. That is
  the honest limit of a $0 sandbox with two manual sources.
- GitHub disables scheduled workflows after 60 days without repository activity; then
  `make check-expiry` (run at the start of each work session) is the safeguard.
- To remove the setup: delete the provider, the pool, the service account and the custom role
  (owner action; deleting cloud resources needs the owner's approval).
