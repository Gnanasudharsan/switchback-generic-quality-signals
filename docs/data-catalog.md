# Data catalog

Every source Switchback ingests, how it is fetched, and what it is used for. Row counts,
checksums, export dates and the BigQuery table of every source are recorded in
[`data/MANIFEST.json`](../data/MANIFEST.json), and summary numbers in
[`results/ingest_summary.json`](../results/ingest_summary.json). This page has no hand-typed
counts.

`make ingest` runs every source in order (`switchback/ingest/registry.py`). Each one:

1. downloads through the polite client (`switchback/ingest/http.py`). The client sends a
   descriptive User-Agent, honors robots.txt and Crawl-delay, enforces per-host minimum
   intervals, retries with exponential backoff, and caches every response under `data/cache/`;
2. keeps the raw files under `data/raw/<source>/` (gitignored) and hashes them into the manifest;
3. validates every row with a Pydantic model. Failures go to `data/rejected/<table>.jsonl` with
   the errors, and are counted in the manifest;
4. stages valid rows as Parquet (`data/staged/`) and batch-loads them with `WRITE_TRUNCATE` into a
   `raw_*` dataset in the BigQuery sandbox. There is no streaming and no DML (ADR 0001).

The first run makes the snapshot (protocol-v1, Section 2). Re-runs read from the cache, so they
rebuild the same tables, for example after sandbox tables expire at 60 days. Nothing is
re-downloaded after results have been examined except through a logged deviation.

## Fetch scope

FAERS, SDUD and the label sources are far too large to take whole. They are restricted to a
**candidate ingredient set** (`switchback/ingest/scope.py`, table `raw_nlm.scope_ingredients`).
That set comes from in-period Class I/II drug recalls whose product resolves, through its NDCs
or RxCUIs, to a single-ingredient tablet or capsule.

The set is a **superset** of what protocol-v1 can select: the ANDA, multisource, event-grouping
and firm-resolution rules are applied later. Each in-period recall record's scope decision is
kept in `raw_nlm.scope_decisions`.

## Sources

### openFDA drug enforcement (recalls)

| | |
|---|---|
| Fetch | Bulk file listed in `https://api.fda.gov/download.json` (`drug/enforcement`) |
| Terms | <https://open.fda.gov/terms/>. Public data, CC0; openFDA notes the data is unvalidated and must not be used for medical decisions |
| Coverage | All drug enforcement reports since 2004 (as published at the export date) |
| Granularity | One row per recalled product (`recall_number`), grouped by `event_id` |
| Key fields | `recall_number`, `event_id`, `classification`, `recalling_firm`, `reason_for_recall`, `recall_initiation_date`, `center_classification_date`, `report_date`, `product_description`, `openfda.*` |
| Table | `raw_openfda.enforcement` |
| Added in Phase 2 | `reason_categories`, `reason_primary_category` and `reason_labeling_only` (Appendix A rules, verbatim, in `switchback/ingest/recall_reasons.py`); `ndcs_in_text` (hyphenated NDCs found in the product description and code info) |
| Known issues | Most records have no `openfda` annotation, so NDCs must be read from free text. `recall_initiation_date` is set by the firm. Product descriptions name a "Manufactured by" firm that often differs from the recalling firm |
| Used for | Cases and control exclusion (protocol Sections 3–4) |

### openFDA NDC directory

| | |
|---|---|
| Fetch | Bulk file (`drug/ndc`) |
| Terms | As above |
| Coverage | **Current** listings only |
| Granularity | Product (`product_ndc`) and package (`package_ndc`) |
| Key fields | `labeler_name`, `active_ingredients`, `dosage_form`, `route`, `marketing_category`, `application_number`, `openfda.manufacturer_name`, `openfda.rxcui` |
| Tables | `raw_openfda.ndc_products`, `raw_openfda.ndc_packages` |
| Known issues | Delisted products are absent; RxNorm NDC history covers them. `labeler_name` is the labeler, which may be a repackager or distributor rather than the manufacturer |
| Used for | Product identity: dosage form, route and generic status (protocol step 2–3); manufacturer names used in FAERS attribution |

### NLM RxNorm (RxNav API)

| | |
|---|---|
| Fetch | `https://rxnav.nlm.nih.gov/REST/`: `ndcstatus`, `rxcui/{id}/historystatus`, `rxcui/{id}/related`, `rxcui/{id}/allhistoricalndcs` |
| Terms | <https://lhncbc.nlm.nih.gov/RxNav/TermsofService.html>. No license needed for RxNorm-sourced content; at most 20 requests per second (we use 10) |
| Coverage | Live API at fetch time; NDC history reaches back to the 2000s |
| Tables | `raw_nlm.ndc_status`, `raw_nlm.concepts`, `raw_nlm.scope_decisions`, `raw_nlm.scope_ingredients`, `raw_nlm.ingredient_ndcs` |
| Known issues | `ingredient_ndcs` lists NDCs of **current** clinical/branded drug concepts. NDCs whose only concept was retired may be missed; `raw_medicaid.ndc_year_totals` lets Phase 3 measure how much utilization falls outside the list |
| Used for | NDC → ingredient, dose form, single-ingredient check (protocol steps 3–4); the SDUD filter; FAERS substance names |

### Medicaid State Drug Utilization Data (SDUD)

| | |
|---|---|
| Fetch | Yearly CSVs listed in the data.medicaid.gov metastore, 2012–2025 |
| Terms | Public CMS data (<https://data.medicaid.gov/>). Cells with fewer than 11 prescriptions are suppressed by CMS |
| Granularity | State × quarter × NDC × utilization type (FFSU fee-for-service, MCOU managed care) |
| Key fields | `ndc11`, `labeler_code`, `units_reimbursed`, `number_of_prescriptions`, `suppression_used` |
| Tables | `raw_medicaid.utilization` (study NDCs only), `raw_medicaid.ndc_year_totals` (every NDC, yearly totals) |
| Filtering | Each ~1 GB yearly file is streamed once. Its SHA-256 is recorded, and only rows for study NDCs are written to `data/raw/sdud/sdud_<year>_study_ndcs.csv.gz`, verbatim. The full files are not kept on disk (D-007) |
| Known issues | Medicaid only. Files are restated over time (the manifest records each year's CMS `modified` stamp). State `XX` rows are national totals and must not be added to state rows |
| Used for | Signal S4 (market-share shift) and the multisource rule (protocol step 6) |

### openFDA drug adverse events (FAERS)

| | |
|---|---|
| Fetch | `https://api.fda.gov/drug/event.json` with `count=receivedate`, aggregation queries only: no individual report is downloaded |
| Terms | As above. **Reports do not establish causation.** Counts are not incidence |
| Coverage | Receive dates 2004-01-01 to 2025-12-31 |
| Granularity | Daily report counts per series |
| Series | Per scope ingredient: `ingredient/all`, `ingredient/quality`. Per manufacturer of the ingredient: `unique/{all, quality, serious, consumer, quality_serious, quality_consumer}` (the planned `listed` series were dropped, D-009). The exact `search` expression of every series is stored |
| Tables | `raw_openfda.faers_series`, `raw_openfda.faers_daily` (non-zero days only) |
| Known issues | openFDA's `openfda.manufacturer_name` on a generic drug lists every labeler whose product matches the drug name, so unique attribution is rare. openFDA does not correlate nested drug fields within a report (D-006). Request URLs over 8,192 bytes get HTTP 414: 2,181 ibuprofen and acetaminophen unique series are stored as `query_too_long` and computed from the bulk files instead (D-011, D-012) |
| Used for | Signals S1–S3, SA3, SA7 (SA6 is not computable from aggregates, D-009) |

Appendix B preferred terms were checked for existence by exact name (a yes/no per term; counts
were not recorded). The result is in the manifest note for `openfda_faers`.

### openFDA FAERS bulk files (only for `query_too_long` series)

| | |
|---|---|
| Fetch | `https://download.open.fda.gov/drug/event/<quarter>/drug-event-NNNN-of-NNNN.json.zip`, listed in `https://api.fda.gov/download.json` (export 2026-12-07: 1,799 partitions, ~115 GB zipped, 21.05M reports). Polite interval 1 s per worker, 4 workers |
| Terms | Same as the openFDA API (public domain, CC0; no warranty). **Reports do not establish causation** |
| Coverage | All quarters in the export (2004 Q1 onward); counts use receive dates 2004-01-01 to 2025-12-31, as the API series do |
| Granularity | Report (processed locally only) → daily counts per series (loaded) |
| Local processing | Each zip is streamed once: SHA-256, size and record count (checked against the index) go to the manifest. A compact record is kept for each report naming a target substance (acetaminophen, ibuprofen, plus three validation ingredients), plus the id and version of every report. Then the zip is deleted. The extracts stay in `data/raw/openfda_faers_bulk/` (gitignored) |
| Key fields | `safetyreportid`, `safetyreportversion`, `receivedate`, `serious`, `primarysource.qualification`, `patient.reaction.reactionmeddrapt`, `patient.drug.drugcharacterization`, `patient.drug.openfda.substance_name`, `patient.drug.openfda.manufacturer_name` |
| Tables | `raw_openfda.faers_bulk_series`, `raw_openfda.faers_bulk_daily`: **aggregate counts only**, same `series_id` as the API tables, only for the API's `query_too_long` series. `faers_bulk_daily.counting` is `api_equivalent` (every record, as the API counts) or `latest_version_dedup` (one record per `safetyreportid`) |
| Known issues | openFDA serves only the latest version of versioned reports, but legacy 2004–2011 records without a version can appear twice; the API counts both (D-012). The API's `meta.last_updated` (2026-10-28) and the bulk `export_date` (2026-12-07) are different kinds of date; equal record totals (21,054,159) confirm the same release. FDA's FAERS ASCII files were not used because they lack the `openfda` fields the attribution rule needs (D-012). Reaction terms vary in case in older records; openFDA matches them ignoring case, and so does the local method since D-013 |
| Used for | Signals S1–S3 for ibuprofen events and S2 for acetaminophen events, but only if validation passes (`results/faers_bulk_validation.json`, D-012) |

### Product labels: openFDA drug labels and DailyMed SPL

| | |
|---|---|
| Fetch | `https://api.fda.gov/drug/label.json` by scope substance (identity fields only); `https://dailymed.nlm.nih.gov/dailymed/services/v2/spls/{set_id}.xml` for single-ingredient oral set IDs |
| Terms | openFDA terms; DailyMed content is public NLM/FDA data |
| Coverage | Current label versions only |
| Tables | `raw_labels.openfda_labels` (with "Manufactured by / Distributed by" lines), `raw_labels.spl_establishments` (labeler, registrant and establishments with DUNS and operations such as MANUFACTURE or PACK) |
| Known issues | Establishment sections are optional and current only, so they cannot show which site made a lot that was recalled years ago. In the 2026-12-10 run, 13 of 22,233 set IDs (0.06%) have no establishment rows: 12 are in the openFDA label index but return HTTP 404 from DailyMed, and 1 (`61c3866e-401d-48b3-a0d2-1e24a33ab512`) returns a 4-byte body. Re-checked on 2026-12-10; these are gaps in the source, not network errors. The count is in the manifest notes |
| Used for | Phase 3: telling manufacturers from repackagers, relabelers and distributors |

### FDA Orange Book

| | |
|---|---|
| Fetch | `https://www.fda.gov/media/76860/download` (data files zip) |
| Terms | Public FDA content |
| Coverage | **Current** edition only |
| Table | `raw_fda.products` |
| Key fields | `application_number` (NDA/ANDA + number), `te_code`, `rld`, `market_type` |
| Known issues | TE codes are as of the snapshot, not as of each recall date |
| Used for | Same-TE-code alternatives (Phase 7); generic status cross-check |

### FDA warning letters

| | |
|---|---|
| Fetch | The listing's own DataTables JSON endpoint (`/datatables/views/ajax`, 1,000 rows per request), then the page of each drug-quality letter |
| Terms | Public FDA content. fda.gov robots.txt sets `Crawl-delay: 30`, so every request is ≥30 s apart; the full-text pass takes hours and is resumable from the cache |
| Coverage | Letters FDA currently posts in the listing. Older letters are in FDA's web archive and are not included |
| Tables | `raw_fda.listing` (all letters), `raw_fda.letter_text` (CDER / pharmaceutical-quality letters whose subject mentions CGMP, adulteration or API) |
| Key fields | `letter_issue_date`, `posted_date`, `issuing_office`, `subject`, `company_name`, `marcs_cms_number`, `cfr_sections` |
| Used for | Signal S5 and control exclusion; Phase 4 extraction (cited 21 CFR sections are the evaluation labels) |

### FDA inspection classifications (manual download)

The FDA Data Dashboard serves its export through an embedded Qlik widget with no file URL, so
this file is downloaded by hand:

1. Open <https://datadashboard.fda.gov/oii/cd/inspections.htm>.
2. **Download Dataset → Entire Inspections Dataset**.
3. Save the `.xlsx` into `data/manual/fda_inspections/`, then run
   `uv run switchback ingest --source fda_inspections`.

| | |
|---|---|
| Table | `raw_fda.inspections` |
| Key fields | `fei_number`, `legal_name`, `inspection_end_date`, `classification` (NAI/VAI/OAI), `product_type`, `project_area` |
| Known issues | Covers inspections FDA has classified and published. Classification is by site (FEI), not by product |
| Used for | Signal S5 (OAI) |

### FDA import alerts (manual save)

`www.accessdata.fda.gov` answers scripted clients with an "abuse detection" page. Switchback
does not imitate browsers or work around bot detection, so the pages are saved by hand:

1. In a browser, open FDA's import alerts page
   (<https://www.fda.gov/industry/actions-enforcement/import-alerts>) and look up each alert by
   number:
   - **66-40**: detention without physical examination of drugs from firms that have not met
     drug GMPs;
   - **99-32**: detention without physical examination of products from firms refusing FDA
     foreign establishment inspection.

   These two are the import alerts that count for signal S5 (D-008).
2. Save each as **Webpage, HTML only** into `data/manual/fda_import_alerts/` (e.g. `66-40.html`).
3. Run `uv run switchback ingest --source fda_import_alerts`.

| | |
|---|---|
| Table | `raw_fda.red_list` |
| Key fields | `import_alert`, `firm_name`, `fei_number`, `country`, `date_published` |
| Known issues | The current page lists firms **currently** on the Red List; firms already removed do not appear, so older additions are under-counted (reported in Phase 5) |
| Used for | Signal S5 and control exclusion |

## Phase 3 models (identity and marts)

Built by `make models` (Dataform, ADR 0005) from the raw tables and the firm resolution of
`switchback resolve-firms` (ADR 0004). Counts are from `results/models_build.json` and
`results/entity_resolution.json`.

| Mart | Grain | Notes |
|---|---|---|
| `dim_firm` | resolved firm | Identifiers (labeler codes, FEIs, DUNS) and record counts per source |
| `dim_product` | product NDC (primary listing) | Labeler → firm → ingredient → form and family → strength → TE code; labeler role |
| `fct_recall_events` | protocol event | Steps 1–6 applied; 180-day chaining; `s5_assessable` (step 8) |
| `fct_warning_letters` | letter | Firm, issue date, posting date |
| `fct_import_alerts` | firm on an alert | Firm, publish date |
| `fct_inspections` | inspection | Firm, end date, most severe classification, `is_drug_oai` |
| `fct_faers_weekly_by_firm_product` | firm × ingredient × attribution × variant × week | `firm_unique` (primary, D-015), `name_unique` (SA12), `ingredient` (`firm_key = 'ALL'`) |
| `fct_sdud_quarterly_share` | firm × ingredient × family × quarter | Units, prescriptions, share, suppressed rows |
| `mart_regulatory_timeline` | public action | Recalls, letters, import alerts, inspections per firm |

### What the models resolve and what they cannot

- **Recall records → products.**
  - 12,649 records are in the index period (step 1). 5,930 of them cite no NDC at all and stay
    excluded: product text is not parsed.
  - The current NDC directory alone resolves 1,110 records as generic (ANDA). With 582 records
    passing steps 1–6, it forms 377 events; this is the sensitivity set.
  - Many recalls cite NDCs that the directory no longer lists. For those NDCs, generic status
    comes from RxNav's archived SPL marketing category (`switchback ndc-history`), and the
    dosage-form family comes from RxNorm via the committed mapping
    [rxnorm-dose-form-families.md](rxnorm-dose-form-families.md).
  - Both sources were validated against the directory: ANDA status agrees on 98.29% of NDCs and
    the family on 98.95% (D-017).
  - The recovered set (primary) has 2,348 generic records, 1,235 eligible records and 684 events.
- **Dosage-form family.** The directory decides whenever it lists the NDC. RxNorm (through the
  mapping table) is used only otherwise, for recalls and SDUD history alike. SDUD uses it for
  120,431 of 192,987 firm-quarter rows.
- **Single ingredient.** RxNorm's ingredient is accepted only when the NDC directory (where it lists
  the product) also lists one active ingredient. RxNorm NDC lists map 94 levothyroxine +
  liothyronine products to levothyroxine alone.
- **Labeler role.** openFDA sets `is_original_packager` only when true. A product that openFDA
  harmonized but did not mark is treated as a repackager or relabeler; 75% of them carry known
  repackager names. SPL establishment operations separate manufacturers from labelers that do not
  manufacture (distributors or contract-made products). They cover only products with a fetched
  label. Distributors cannot be told apart from contract-manufactured own brands.
- **TE codes.** These are set per application, and only when all of the application's Orange Book
  products share one code (385 products have several). Strength-level matching across sources is
  not attempted.
- **Firms.**
  - Companies are linked through identifiers and names (ADR 0004).
  - Acquisitions and differently named subsidiaries are not merged.
  - 171 labeler codes have labeler names that resolve to more than one firm; the firm with the
    most products is used (`int_labeler_firms.n_firms`).
  - SDUD labeler codes not in the current NDC directory are kept as their own entity
    (`firm_key = 'L' + code`).
- **Data facts found by assertions:**
  - The inspection file repeats an inspection per product type and project area, and has 190
    exact duplicate rows.
  - A product NDC can be listed twice (finished drug and drug for further processing).
  - 49 SDUD rows carry a labeler code that differs from the NDC's own.
  - 11,563 SPL entries have no name.
  - One warning letter's posting date is 24 days before its issue date.
- **Inspections** have no classification decision date; `inspection_end_date` is used (D-016).
- **FAERS attribution (D-015).** The primary series count a report for firm *F* when it names
  any spelling of *F* (current names plus openFDA-observed spellings that resolution assigns to
  *F*) and no spelling of another maker firm of the ingredient (`switchback faers-firm-series`,
  `raw_openfda.faers_firm_series` / `faers_firm_daily`, `results/faers_firm_series.json`).
  Where that query equals the Phase 2 per-name query, the Phase 2 counts are reused. The Phase 2
  per-name series stay as sensitivity analysis SA12. Firm-level queries longer than openFDA
  accepts are not computed (the D-012 bulk extracts kept only current names); those series are
  listed in `stg_faers_firm_series` with `source = 'none'` and are not assessable for S1–S3 in
  the primary analysis: 1,501 pairs in 15 ingredients for `all`/`serious`/`consumer`, 1,633
  pairs (adding bupropion and gabapentin) for the `quality` variants. That affects 19 and 22 of
  the 684 primary events (`results/faers_too_long_events.json`). Firm-level counts inherit
  firm-resolution error (ADR 0004).
- **Events with no FAERS series.** 383 of 684 primary events (174 of 377 in the sensitivity set)
  have no FAERS firm series under either attribution: openFDA names only labelers with current
  products, and for all but 16 of these events the firm no longer lists the ingredient. These
  events are "insufficient data" for S1–S3 (protocol Section 6).

## Phase 4 extraction tables (warning letters)

Written by `switchback load-extractions` (batch load, `CREATE OR REPLACE`) for the **frozen**
prompt version only (v4, sha256 `032f01cb…6a61`, `results/warning_letter_prompt_freeze.json`);
built by `dataform run --tags=extract` (not part of `make models`). Design: ADR 0006 (with its
two amendments), D-018 and D-021. Model: local `qwen3:14b` served by Ollama, pinned by digest
and recorded as `qwen3:14b@bdbd181c33f2` on every row. Output files (not committed):
`data/staged/extract/qwen3-14b-bdbd181c33f2/v4/{dev,test}.jsonl`, each with a progress file and a
completion marker.

| Table | Grain | Notes |
|---|---|---|
| `raw_fda.letter_extractions` | letter (dev and test sets) | LLM output: categories, product types, severity cues, evidence quotes verified against the letter (normalization v2, matching v3; D-021); prompt version and SHA-256, pinned model and the model recorded on the last attempt, number of attempts, status (`ok`/`rejected`; rejected letters have no categories) |
| `raw_fda.letter_cfr_truth` | in-scope letter | Charge citations of 21 CFR parsed by regex (no model) and their mapped categories; `has_ground_truth` |
| `sb_staging.stg_letter_extractions` | letter | The two joined; assertions on unique letter, allowed categories, evidence category within the letter's categories, served model equal to the pinned model |

- **Split:** 638 in-scope letters; 128 dev / 510 test, seed 20261211, stratified by year
  (`results/warning_letter_split.json`). 496 letters have ground truth (96 dev / 400 test).
- **Quotes:** a quote passes only if it is in the letter after normalization, ignoring nothing
  but its first character's case and one trailing `. , ; :`. Rejected letters (altered quotes
  after one retry, invalid or cut-off output) are kept as rows with status `rejected`.
- **Dev-scoring exclusion:** `aerosol-and-liquid-packaging-inc-676746-07242024` is loaded like
  every letter but left out of dev scoring (its sentence was prompt v3's worked example).
- **Loaded (2026-12-12):** 638 rows in each raw table; `stg_letter_extractions` has 128 dev
  letters (110 accepted, 18 rejected) and 510 test letters (395 accepted, 115 rejected), one
  model version and one prompt hash per set; 3 assertions pass
  (`results/letter_extractions_build.json`). `make models` (tag `models`) was rebuilt after the
  load: 35 tables, 84 assertions pass (`results/models_build.json`). Scores:
  `results/warning_letter_extraction_eval.json` (test) and `results/warning_letter_dev_eval_v4.json`
  (dev); method in `docs/warning-letter-evaluation.md`.
- **Caveat:** an extraction restates what FDA's letter says; it is a signal for review, not
  evidence of a quality defect, and says nothing about a firm beyond the letter.

## Publication lags

Protocol-v1 assumed FAERS is available 13 weeks after receipt, SDUD 26 weeks after quarter end,
and regulatory actions at 0 weeks. The measured lags are in `results/ingest_summary.json`
(`publication_lags`). Any difference from those assumptions is logged in
`docs/deviations.md`.

## Limitations

- **FAERS attribution coverage is a lower bound.** openFDA matches `openfda.substance_name` and
  `openfda.manufacturer_name` exactly and case-sensitively, with no trimming of spaces and no
  handling of punctuation (probed on 2026-12-10, `results/faers_match_audit.json`). A report whose
  substance or manufacturer is spelled differently from the target list is missed by the API
  series and by the local bulk method alike (D-013 keeps the two identical). So attribution
  coverage is a lower bound: ingredient counts and the reports credited to firm *F* miss any
  report naming them under a variant spelling. One exception runs the other way: unique
  attribution excludes other manufacturers by exact name, so a report naming another firm
  under a variant spelling is not excluded and can be credited to *F* alone. Reaction terms
  differ: openFDA ignores their case, and so does the local method (D-013).
  Measured on a 4-partition sample (48,000 reports, `results/faers_match_audit.json`): 213
  manufacturer mentions use 28 variant spellings of target firm names (for example
  `Northstar Rx LLC` and `NORTHSTAR RX LLC` for `NorthStar Rx LLC`); no substance-name variants
  were found.
  From Phase 3 the primary FAERS series resolve these spellings to firms (D-015), which removes
  both effects for every spelling openFDA reports for a scope ingredient. Spellings that
  resolution leaves unlinked are still neither credited nor excluded.
