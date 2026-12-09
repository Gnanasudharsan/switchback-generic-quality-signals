# ADR 0003: Ingestion design: bulk where possible, aggregates for FAERS, a fetch scope for big sources

- Status: accepted
- Date: 2026-12-09
- Evidence: [`docs/data-catalog.md`](../data-catalog.md), [`data/MANIFEST.json`](../../data/MANIFEST.json),
  deviations D-006 to D-008

## Context
Phase 2 must ingest ten sources reproducibly, at $0, politely, and within two hard limits: the
BigQuery sandbox's 10 GiB of storage and about 15 GiB of free disk on the build machine. Phase 2
probes found the following:

- openFDA publishes **bulk files** for enforcement (about 4 MB) and the NDC directory (about 27 MB).
  The FAERS bulk set is about 115 GB, and the label set is about 1.8 GB.
- FAERS has 50,000–220,000 reports per common generic ingredient. On generic drugs,
  `openfda.manufacturer_name` lists every labeler of the drug name.
- Each yearly SDUD file is about 1 GB.
- `www.fda.gov` sets `Crawl-delay: 30`. `www.accessdata.fda.gov` answers scripts with an
  abuse-detection page. The Data Dashboard export is a Qlik widget with no file URL.

## Decision
1. **One polite client for everything** (`switchback/ingest/http.py`):
   - a descriptive User-Agent;
   - robots.txt and Crawl-delay for web pages;
   - per-host minimum intervals enforced across threads;
   - backoff on 429/5xx;
   - a disk cache keyed without secrets.

   The client never imitates a browser.
2. **Bulk files for small openFDA endpoints.** Enforcement and the NDC directory are taken whole
   from openFDA's download index. That costs openFDA less than paging the API, and the export
   date is recorded.
3. **FAERS by aggregation only.** `count=receivedate` returns a full daily series in one request.
   - Each series is stored as data, together with its exact `search` expression.
   - Unique attribution uses an `AND NOT` clause over the ingredient's other manufacturers (D-006).
   - No individual report is downloaded.
4. **A fetch scope for big sources.** FAERS, SDUD and labels are limited to a candidate ingredient
   set. It is built from in-period Class I/II recalls that resolve to a single-ingredient tablet
   or capsule (`switchback/ingest/scope.py`).
   - The set is a deliberate superset of what protocol-v1 can select, and every recall record's
     decision is kept.
   - If a later phase finds an eligible ingredient outside the scope, that is a logged gap, and it
     is fixed by widening the scope and re-ingesting.
5. **SDUD streamed and filtered on the fly** (D-007). The SHA-256 of the full stream is recorded,
   the matching rows are kept verbatim, and per-NDC totals for all NDCs allow a coverage check.
6. **Manual files for sites that block scripts** (D-008). The owner saves them in a browser into
   `data/manual/`, and they are hashed into the manifest with `access = manual`.
7. **Validation before loading.** A Pydantic model per table drives both validation and the
   Parquet/BigQuery schema. Rejected rows are logged with their errors and counted, never silently
   dropped.

## Consequences
- `make ingest` rebuilds every table from the cache, without re-downloading. This matters because
  sandbox tables expire after 60 days.
- FAERS firm-level series are approximate in a documented way: report-level clauses and current
  manufacturer lists. Expect many "insufficient data" results for generics. The protocol
  anticipated this.
- Two sources depend on a manual step, so a fresh clone cannot ingest them unattended.
- The current-only snapshots limit what can be reconstructed historically: the Orange Book, the
  NDC directory, labels and the import-alert Red List. These limits are listed in the data catalog.
