# Runbook

Operational procedures for the BigQuery sandbox. The warehouse is disposable: every table is
rebuilt from local files plus code (ADR 0001, ADR 0003).

## Limits to watch

| Limit | Sandbox value | How to check |
|---|---|---|
| Storage | 10 GiB | `uv run switchback ingest-report` → `bigquery_storage` in `results/ingest_summary.json` (per dataset and largest tables) |
| Queries | 1 TiB billed per month | Same file, `bigquery_storage.month_query_bytes` (reads `INFORMATION_SCHEMA.JOBS_BY_PROJECT`) |
| Table lifetime | 60 days after the last load | `make check-expiry` |

Large tables use integer-range partitions on a year column, never date partitions, because the
sandbox expires date partitions by their partition date (D-010). Filter on `year` (SDUD) or
`receive_year` (FAERS), and on the clustering columns, to keep scans small.

## Scheduled keep-alive and freshness check (GitHub Actions)

The `refresh` workflow (`.github/workflows/refresh.yml`, ADR 0008) runs every Monday at 06:17
UTC and on demand (`gh workflow run refresh`). It signs in with Workload Identity Federation
(`infra/wif/setup.sh`; no key, no secret), then `switchback refresh-check`:

1. sets every `raw_*` and `sb_*` table's expiry to 59 days from now (metadata only, no data read);
2. compares openFDA's export dates with the snapshot in `results/ingest_summary.json` and lists
   newer upstream data in the job summary;
3. fails if a kept table still expires within 14 days (GitHub then emails the owner).

It does **not** load new data. When the job summary shows newer upstream data and you want it,
run the rebuild below locally, then `make export`, commit, and push: Vercel rebuilds the site.
Run the same check locally with `uv run switchback refresh-check --dry-run` (changes nothing).

GitHub disables scheduled workflows after 60 days without repository activity; re-enable it on
the Actions tab if that happens. Until it runs again, the expiry rules below apply.

## Table expiry: warning and rebuild

`make check-expiry` lists every `raw_*` table's expiry and **exits 1 if any table expires within
14 days**. Run it at the start of each work session (it is also part of the rebuild below).

When it warns, or after tables have expired:

1. `make doctor`: checks that the keys file and tools are present.
2. `make ingest`: rebuilds every `raw_*` table from the local cache and raw files.
   - Nothing is downloaded again: openFDA bulk files, the SDUD extracts and every API or page
     response are already on disk. The one exception is the openFDA download index, which is
     re-read to check the export date.
   - Each load resets the table's expiry to 60 days.
3. `uv run switchback resolve-firms`: rebuilds the firm-resolution tables (`raw_identity`)
   that the models read.
4. `make models`: rebuilds every Dataform table (`sb_staging`, `sb_intermediate`, `sb_marts`)
   and runs the assertions, all with `CREATE OR REPLACE`, so table names stay the same.
5. `make check-expiry`: confirm every table now expires about 60 days out.
6. `uv run switchback ingest-report`: refresh `results/ingest_summary.json`.
7. Refresh the Looker Studio extract (next section).

If the local `data/` directory is lost, step 2 downloads everything again. That takes much longer
(FAERS and the fda.gov 30-second crawl delay dominate; see the timings below), and the snapshot
date changes. That is a protocol deviation and must be logged before any results are produced.

### Measured rebuild time (from the local cache)

| Part | Time | Notes |
|---|---|---|
| SDUD: re-stage about 30.7M rows from the 14 yearly extracts, then load | 24 min 8 s (1,448 s) | dominant step; includes the drop and re-create for the new layout |
| Enforcement, NDC directory, Orange Book, RxNorm, inspections, import alerts | 2 min 12 s (132 s) | from cache; 11 tables |
| FAERS API series (52,166 queries) | 11 min 46 s (706 s) | from cache; 9 requests that failed during sleep were fetched again |
| FAERS bulk counts (`openfda_faers_bulk`) from local extracts | 4 min 40 s (280 s) | no download while the extract markers match; release check, counts, validation, load |
| Labels (openFDA labels + DailyMed SPL) | 49 s | from cache; the 13 DailyMed set IDs that return 404 or an empty body are requested again |
| Warning letters (listing + 638 letter texts) | 47 s | from cache; measured on the rerun that fetched the one missing letter |
| `make models` | see `results/models_build.json` | Dataform tables and assertions |

Timings were measured on the build machine on 2026-12-09 and 2026-12-10. The logs are in `data/logs/`
(`sdud_reload.log`, `rebuild_small.log`).

## Looker Studio report refresh

The public Looker Studio report (`docs/looker-studio.md`) reads a Looker Studio **extract**, not a
live BigQuery connection. The extract is a snapshot, so the report keeps working after the
sandbox tables expire. It changes only when refreshed by hand. Automatic updates are off on
purpose: a scheduled update that ran while the tables were expired would fail.

Next expiries (checked 2026-12-13): `raw_*` from **2027-02-07**, `sb_marts` on **2027-02-10**.
`make check-expiry` warns 14 days ahead.

To refresh, after a rebuild that ended without errors (steps 1–6 above):

1. Check that the source tables exist again:
   `bq show switchback-sbx-12012012:sb_marts.mart_regulatory_timeline`. The expiry should be about
   60 days out.
2. In Looker Studio, open the data source `Switchback — public FDA actions (extract)` →
   **Edit connection** → **Save and extract**.
3. Open the report and change the extract date in the header text box. Check that the scorecards
   match the new row counts (`results/models_build.json`, `regulatory_actions`).
4. Add a line to `docs/requests.md` with the refresh date.

Do nothing in Looker Studio if the tables have expired and no rebuild has run: the extract keeps
showing the last snapshot, with its date. Never turn on automatic updates.

## Manual sources

Two sources come from files saved by hand, because the sites block scripts (D-008). The steps
are in `docs/data-catalog.md`. Their files live in `data/manual/` and are reused by every rebuild.

## Long first-time fetches

`make ingest-status` shows progress of the FAERS count queries and the warning-letter text,
counted from the HTTP cache. A run that is stopped resumes where it left off: cached responses
are never fetched again.

## First-time downloads (for reference)

A full re-download of the openFDA FAERS bulk files (1,799 partitions, about 120 GB) took 2 h 50 min (10,223 s) on 2026-12-10 with 2 parallel downloads. `download.open.fda.gov` paused the run for about 10 minutes roughly every 30–40 minutes (failed-steps row 15), so throughput averaged about 12 MB/s. Use at most 2 parallel downloads, and never run a second download job against the host at the same time.
