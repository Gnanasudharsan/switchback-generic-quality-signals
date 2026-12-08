# Feasibility (Phase 0)

Can every locked stack choice run at $0? Each claim below comes from
[`results/feasibility.json`](../results/feasibility.json) (run 2026-12-07 21:12 UTC, commit
`e7b4b8c`, clean tree) or from Google's documentation, which is linked. Reproduce with
`make feasibility`.

## Environment
| Item | Value |
|---|---|
| GCP project | `switchback-sbx-12012012`, created 2026-12-07, **no billing account linked** (`gcloud billing projects describe` → `billingEnabled: False`) |
| BigQuery location | `US` |
| Auth | Application Default Credentials (user login, scope `cloud-platform`); no service-account keys |
| Dataform CLI | `@dataform/cli` 3.1.5 (pinned) |
| Python client | `google-cloud-bigquery` 3.47.0 |

## Documented sandbox limits
Source: [BigQuery sandbox](https://docs.cloud.google.com/bigquery/docs/sandbox) (read 2026-12-01).
- Storage: 10 GiB for the life of the project.
- Queries: 1 TiB processed per month.
- Tables, views and partitions expire automatically after 60 days.
- Not supported (the list is open-ended): DML, streaming, continuous queries, BigQuery Data
  Transfer Service, and edition-only features. BigQuery ML and Dataform are not mentioned.

## Spike results
| # | Question | Result | Evidence |
|---|---|---|---|
| 1 | Can we create a dataset? | **Yes** | `sb_spike` created in `US`; default table expiration **60.0 days** |
| 2 | Can we load a file with a batch load job? | **Yes** | 5-row CSV loaded; table expires 2027-02-05 (60 days later) |
| 3 | Is DML blocked? (proves sandbox) | **Yes, blocked** | `INSERT` → HTTP 403: "DML queries are not allowed in the free tier" |
| 4 | Does `CREATE OR REPLACE TABLE … AS SELECT` work? | **Yes** | 5 rows; 10,485,760 bytes billed (the 10 MB per-query minimum, counted against the free 1 TiB) |
| 5 | Does BigQuery ML `ARIMA_PLUS` train, and does `ML.DETECT_ANOMALIES` run? | **Yes** | Model trained on 26 weekly points; anomalies flagged at 2024-05-20 (the planted spike), 2024-05-27 and 2024-06-03 |
| 6 | Does Dataform core compile and run one table plus assertions? | **Yes** | `dataform run` exit 0; table built; `uniqueKey` and `rowConditions` assertions passed (Dataform creates them as views) |
| 7 | Does the openFDA key work? | **Yes** | HTTP 200 |
| 8 | Does the Gemini key work? | **Yes** | HTTP 200; 50 models listed, including `gemini-2.5-flash` and `gemini-3.5-flash` |

The objects created were checked afterwards. All of them (4 tables, 2 assertion views, 1 model)
expire on 2027-02-05, so models and views expire too, not only tables. Total storage is under 1 KB.

## What this means for the design
1. **Write pattern.** Only batch load jobs (`WRITE_TRUNCATE`) and `CREATE OR REPLACE`. No MERGE,
   INSERT, UPDATE or DELETE anywhere, and no Dataform `incremental` actions. Dataform `table` and
   `view` actions and assertions work.
2. **Everything is rebuildable.** Every object expires 60 days after it was last written, so
   `make ingest models backtest` must rebuild the whole warehouse from local raw files and code.
   Results the site depends on are exported to JSON in the repo (Phase 8), not left in BigQuery.
3. **Query budget.** Each query bills at least 10 MB. With 1 TiB per month that allows about 100,000
   minimum-size queries, so query count won't be the constraint. Large scans (SDUD, FAERS) will be,
   which is why SDUD is filtered locally before loading.
4. **Anomaly detection.** The primary method is BigQuery ML `ARIMA_PLUS` with `ML.DETECT_ANOMALIES`,
   so no fallback is needed. The toy run also flagged the two weeks *after* the planted spike. That
   is only a smoke test, not an evaluation, but it is a reminder that a single spike can cause
   follow-on flags. Phase 5 will count such flags under the pre-registered protocol rather than
   assume them away.
5. **Dataform stays.** No switch to dbt is needed.

## Not tested in Phase 0
- **Workload Identity Federation** for scheduled refresh from GitHub Actions. This is deferred to
  Phase 9. Until then, refresh is manual (`make` targets run locally).
- Sandbox behavior of `EXPORT DATA`, external tables, and BigQuery ML models other than `ARIMA_PLUS`.
  Each will be tested before it is used.

## Operational notes
- The `bq` CLI hung on first use in this environment (its interactive first-run setup), so all
  automation uses the Python client instead (D-002).
- `gcloud auth application-default login` completed only when the `cloud-platform` scope was
  requested alone (`--scopes=https://www.googleapis.com/auth/cloud-platform`). The default scope
  set failed twice with "scope is required but not consented" (D-003).
