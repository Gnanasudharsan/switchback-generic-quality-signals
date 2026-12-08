# ADR 0001: BigQuery sandbox, Dataform core and BigQuery ML as the $0 warehouse stack

- Status: accepted
- Date: 2026-12-07
- Evidence: [`docs/feasibility.md`](../feasibility.md), [`results/feasibility.json`](../../results/feasibility.json)

## Context
Switchback must cost $0. The spec locks Google BigQuery in **sandbox mode** (no billing account),
Dataform core for SQL modeling, and BigQuery ML `ARIMA_PLUS` for time-series anomaly detection,
provided each one works in the sandbox. The fallbacks are dbt-bigquery (only with the owner's
approval) and Python statsmodels/ruptures (logged in an ADR).

The sandbox has three constraints that shape everything downstream:
- no DML and no streaming,
- every table, view and model expires after 60 days,
- 10 GiB of storage and 1 TiB of queries per month.

## Decision
1. **Warehouse:** BigQuery sandbox project `switchback-sbx-12012012` in location `US`, with no billing
   account linked. The feasibility run aborts if DML is ever accepted, because that would mean
   billing had been linked.
2. **Write pattern:** batch load jobs with `WRITE_TRUNCATE`, and `CREATE OR REPLACE TABLE/VIEW/MODEL`.
   Never MERGE, INSERT, UPDATE, DELETE, streaming inserts, or incremental models.
3. **Rebuildability:** the warehouse is disposable. Every object can be rebuilt from local raw files
   plus code with `make` targets. Published results live in JSON files in the repo, not only in
   BigQuery.
4. **Modeling:** Dataform core CLI `@dataform/cli` 3.1.5, pinned and run with `npx`. Only `table`
   (and, where useful, `view`) actions plus assertions. The project id is passed at run time
   (`--default-database`) from `~/.switchback/keys.env`, not committed. `.df-credentials.json` is
   generated and git-ignored, and authentication uses Application Default Credentials.
5. **Anomaly detection:** BigQuery ML `ARIMA_PLUS` with `ML.DETECT_ANOMALIES` is the primary method,
   because it works in the sandbox. Python CUSUM, MaxSPRT and change points remain as
   complementary methods, not fallbacks.
6. **Client:** automation uses the `google-cloud-bigquery` Python client, not the `bq` CLI (D-002).
7. **Front-end toolchain** (recorded here to keep ADRs few in Phase 0): Next.js 16.4.6,
   React 19.3.1, Tailwind 4.3.5 and TypeScript 5.9.3. TypeScript 7.x was not chosen because the
   Next.js toolchain targets 5.x. Every pinned npm version was at least two weeks old when chosen.

## Consequences
- Pipelines are full refreshes. That fits the data, which is small after local filtering, and keeps
  the SQL simple. It does mean no history accumulates inside BigQuery, so any time series has to be
  rebuilt from raw snapshots kept on disk.
- Each query bills at least 10 MB, so the 1 TiB monthly budget allows about 100,000 small queries.
  Large raw sources (Medicaid SDUD, FAERS) are filtered or aggregated *before* they reach BigQuery.
- Objects disappear 60 days after they were last written, so a demo or Looker Studio report has to
  be rebuilt at least that often. Phase 8 and Phase 9 must schedule or document this.
- Scheduled refresh from GitHub Actions (Workload Identity Federation) is untested. Until it is
  proven, refresh is manual.

## Alternatives considered
- **dbt-bigquery:** not needed, since Dataform works.
- **DuckDB/MotherDuck only:** free and local, but the project is explicitly a BigQuery and
  Google Cloud showcase, and BigQuery ML would be lost.
- **BigQuery with billing in the free tier:** same free query allowance and DML would work, but any
  mistake could cost money. The sandbox makes the $0 limit structural rather than a matter of
  discipline.
