# Changelog

All notable changes are recorded here. Format: [Keep a Changelog](https://keepachangelog.com/);
phases are tagged `phase-N`.

## [Unreleased]

### Phase 9 — Hardening, docs, release (in progress)
- Scheduled refresh check (`.github/workflows/refresh.yml`, ADR 0008): every Monday, read-only.
  Fails when a BigQuery table expires within 14 days and reports openFDA exports newer than the
  repo's snapshot. Signs in with Workload Identity Federation (`infra/wif/setup.sh`): provider
  limited to this repository on `main`, service account with metadata-only permissions, no key,
  no GitHub secret. `switchback refresh-check` with unit tests.
- D-038: extending table expiry from CI was tried and dropped; the sandbox refused it on most
  existing tables. One table (`raw_fda.inspections`) kept a later expiry (2027-02-17).
- D-039: site callouts no longer repeat their label when the caveat text starts with it; the
  production Playwright spec checks for it (44/44 pass after the fix).
- README rewritten: results table, architecture diagram, demo GIF recorded from production, stack,
  data sources, recall drill, responsible use, limitations, reproduce in three commands, roadmap.
- `docs/blog-post.md` (first-person write-up, measured facts only) and `docs/interview-guide.md`
  (two-minute demo, architecture walk-through, ten questions with answers from the repo).

### Phase 8 — Website, dashboard, deployment (deployed; pending owner review, not tagged)
- Static Next.js site (TypeScript, Tailwind, static export) with design tokens, light/dark toggle,
  skip link, site icon, Open Graph metadata, robots.txt and sitemap. Pages: Home, Backtest, Signal
  Lab, Recall drill, For pharmacists, Methods & data, Responsible use, About. Every number is read
  from `site/public/data/*.json`; caveats are labelled by content (synthetic, for review, note).
- `switchback export-site`: results files to site JSON (public aggregates and synthetic demo data
  only), with checks for caveats and fictional manufacturers; new `pharmacists.json` with CDS Hooks
  discovery, example cards produced by the service code, and the public sandbox check.
- Deployed on Vercel, production on `main` (root directory `site/`; builds skipped when `site/` is
  unchanged): https://switchback-signals.vercel.app. Repository homepage set; README live-site link
  and badges.
- CDS Hooks demo deployed as a Vercel Python function (https://switchback-cds-hooks.vercel.app):
  Hugging Face Docker Spaces need a paid plan (D-036, ADR 0007). CORS for browser sandboxes;
  molecule-level demo card for RxNorm-coded orders.
- Public CDS Hooks sandbox check passed: card for metformin 500 mg (RxNorm 861007), none for
  amlodipine 5 mg (197361) (`results/deploy/cds_sandbox_check.json`).
- Playwright production checks: 44/44 pass across desktop and mobile, light and dark (every page:
  HTTP 200, heading, footer caveats, no horizontal overflow, color scheme, no console errors or
  failed requests; theme toggle; synthetic labels; site icon).
- Lighthouse on production: 100 in performance, accessibility, best practices and SEO on every
  page, mobile and desktop, one cold run each (after D-037, missing site icon).
- Looker Studio report: click-steps for the owner (`docs/looker-studio.md`), factual public FDA
  records only.

## phase-7 — 2026-12-13 — Recall response, FHIR, CDS Hooks, AI drafts
- Recall response (`switchback recall`, FastAPI `POST /recall-response`): affected synthetic
  members and pharmacies, same-TE-code alternatives from fictional manufacturers, time to list,
  outreach queue pending human approval.
- Synthetic catalog with synthetic NDCs checked absent from real NDC data; TE codes from the
  Orange Book.
- Synthetic FHIR R4 bundle export with a structure check; CDS Hooks discovery and pharmacist cards.
- Round trip through a local HAPI FHIR 9.0.0 server: `$validate` found non-UUID `urn:uuid`
  fullUrls (D-035, fixed); after the fix 0 errors, 61/61 resources created, all references resolve.
- Outreach templates (en, es, zh, vi) with guardrails and readability; optional drafts from the
  approved local model (8/8 English drafts pass guardrails; not more readable than the templates,
  so templates stay the default).
- Non-English outreach templates labelled "unreviewed translation - demo only, not for member use"
  in code, docs and site until a fluent speaker checks them (U-35).
- Write-up `docs/recall-response.md`: recall drill, FHIR round trip (D-035), outreach finding.
- Not in this phase: the public CDS Hooks sandbox test needs a public URL and moves to Phase 8.

## phase-6 — 2026-12-13 — Synthetic members and behavioral signals
- Simulation plan v1 frozen by SHA-256 before any replicate (`docs/simulation-plan.md`).
- Synthea base population (`sim/synthea/VERSION`), dispensing simulator with fictional manufacturers, planted defects and ground truth (`switchback/simulate/`).
- Behavioral signal methods (a)–(f): switch classification, self-controlled comparison, Cox, CUSUM/MaxSPRT, empirical Bayes, negative controls with BH; CLI `switchback simulate` and `switchback evaluate`; unit tests.
- Monte Carlo evaluation of 2,700 replicates with power curves (`results/simulation/v1/`), write-up `docs/simulation-results.md`; D-027 to D-030.
- D-030 diagnosed as a simulator cold-start bug; plan v2 (warm-up, 20% family-wise failure rule, 100 replicates with Cox everywhere) frozen by hash and run: 4,500 replicates; only Cox passes the family-wise rule; composite acceptance not met (D-032, D-033).
- Final (owner R-049): no plan v3. The v2 result is the Phase 6 finding: only the Cox comparison
  against concurrent manufacturers passes the 20% family-wise false-alarm rule.

## phase-5 — 2026-12-13 — Historical backtest
- Backtest pipeline for every pre-registered metric and sensitivity analysis (`switchback/backtest/`),
  analysis map, dry runs of every query, code frozen as `analysis-v1` before any real-data run.
- `analysis-v1` stopped without results: the exact S3b MaxSPRT critical value was too slow on large
  counts; vectorized with identical numbers and S1 detections reused from the cache (D-024).
- New pre-specified sensitivity analyses SA13 (S5 with drug-quality letters and OAI inspections only)
  and SA14 (resolved event firms) (D-025); FDA drug safety communications ingested for SA3(b).
- Single run of `analysis-v1.1` on real data: no detectable early signal for the composite (Δ −1.0
  points, 95% CI −7.4 to 6.0), unchanged in every sensitivity analysis; S5 Holm-informative largely
  by construction of the control rule (`docs/backtest-results.md`).
- D-026 (bug found after results): S4 cannot fire for 380 events without a share series of their
  own. The registered S4 stays primary; a corrected S4 (product identified by recalled labeler
  codes) is reported as a labelled post-hoc analysis: composite decision unchanged (D-031).
- Post-hoc S5 comparisons without the control-selection asymmetry: S5's advantage is largely
  structural (Δ −0.2 points among events whose firm could have been a control); S5 is not a
  validated signal. Lead time stated as conditional on the 98 hits.
- Generated results tables, event index with FDA source links, 684 timeline charts.
- Tag note: `phase-5` points at the docs commit 086de07 (CI green), not at a separate
  `chore(release)` commit. The owner decided to leave the pushed tag where it is (R-049, U-27).

## phase-4 — 2026-12-12 — Warning-letter extraction
- Local extraction with `qwen3:14b` on Ollama (pinned digest, temperature 0, fixed seed); each
  evidence quote must appear in the letter after normalization, or the letter gets one retry
  and is then rejected (ADR 0006 and its amendments, D-018, D-021).
- Three prompt rounds on the dev set only; prompt v4 frozen by hash before any test letter
  (`results/warning_letter_prompt_freeze.json`).
- Evaluated against each letter's own 21 CFR charge citations: end-to-end (primary) and
  accepted-only views, strict score, per category, quote-verification rates and failure types,
  all with Wilson 95% intervals (`docs/warning-letter-evaluation.md`).
- Cut-off answers treated as invalid output (R-040); the quote audit skips them (D-022).
- Extractions loaded to BigQuery (`raw_fda.letter_*`, `sb_staging.stg_letter_extractions`) with
  assertions; disk guard for runs on a 16 GB machine.

## phase-3 — 2026-12-11 — Identity resolution and Dataform models
- Firm entity resolution across eight sources (ADR 0004): identifiers first, then exact,
  compact and conservative fuzzy name rules; ambiguous matches stay unlinked. Evaluated on
  held-out exact-identifier truth with B-cubed and pairwise precision and recall
  (`results/entity_resolution.json`). A record-to-firm crosswalk links every source record.
- Dataform models (ADR 0005): staging, intermediate and marts (`dim_firm`, `dim_product`,
  `fct_recall_events` and its sensitivity table, `fct_warning_letters`, `fct_import_alerts`,
  `fct_inspections`, `fct_faers_weekly_by_firm_product`, `fct_sdud_quarterly_share`,
  `mart_regulatory_timeline`) with unique, not-null, accepted-value, date and referential
  assertions. `make models` rebuilds everything from scratch.
- Product chain NDC → labeler → firm → ingredient → dosage form and family → strength → TE code,
  with labeler roles; the inferred-repackager rule validated on products with a known answer.
- Recall eligibility recovered from RxNav NDC history and an RxNorm dose-form mapping table,
  each validated against the current directory before use; recovered set primary, current set
  as sensitivity analysis (D-017).
- FAERS manufacturer-name variants measured (R-016.2); firm-level unique attribution becomes the
  primary FAERS series and per-name attribution sensitivity analysis SA12 (D-015). Queries too
  long for the API are not assessable for S1–S3 in the primary analysis.
- Operational clarifications of the case definition (D-016), including the required Phase 5
  analysis of S5 without inspections.
- `docs/phase-3-failed-steps.md`: every failed step this phase, with cause, effect and fix.

## phase-2 — 2026-12-10 — Ingestion
- Polite HTTP client: descriptive User-Agent, robots.txt and Crawl-delay, per-host intervals,
  exponential backoff with jitter, `Retry-After` honored, a cap on total retry time per request,
  every retry logged, and an atomic disk cache.
- Sources ingested to the BigQuery sandbox with Pydantic validation and a manifest of checksums:
  openFDA enforcement, NDC directory, RxNorm scope, Orange Book, FDA warning letters (listing and
  CGMP letter text), import alerts 66-40 / 99-32 and inspections (manual files, D-008), openFDA
  labels and DailyMed SPL establishments, Medicaid SDUD (filtered to study NDCs, D-007), and FAERS
  count series (D-006).
- FAERS series rejected by openFDA as too long (D-011) are computed from openFDA bulk files
  (owner-approved exception, D-012). Validated against all answered series of 5 ingredients:
  every series reproduced exactly per day under the primary counting rule.
- Bug found by validation and fixed before any outcome data: case-sensitive reaction matching
  undercounted quality-variant series (D-013). The stale rows were quarantined, then replaced.
  Validation now also requires 99% agreement within every variant. A match audit of every
  compared field found no further differences from openFDA.
- Integer-range partitioning and 60-day expiry handling for the sandbox (D-010); `check-expiry`,
  `ingest-report`, runbook with measured rebuild times.
- Publication lags verified against protocol assumptions (D-014).
- `docs/phase-2-failed-steps.md`: every failed step this phase, with cause, effect and fix.

## phase-1 — 2026-12-08 — Landscape, literature, pre-registered protocol
- `docs/landscape.md`: 21 sources on existing tools and research, with the gap stated neutrally and
  what was not verified listed.
- `docs/literature.md`: 45 verified methods references, each with the basis it was read on
  (full text, abstract or metadata).
- `docs/protocol.md` (tag `protocol-v1`): pre-registered backtest, committed before any outcome
  data was downloaded, with prior exposure to two pre-2014 episodes disclosed.
- ADR 0002: shrinkage IC as the primary disproportionality method, with published test oracles.

## phase-0 — 2026-12-08 — Foundation and feasibility spikes
- Repository layout, `switchback` Typer CLI (`version`, `doctor`, `feasibility`), uv project.
- Secret handling: `~/.switchback/keys.env` parsed in-process, `SecretStr`, names-only reporting,
  error-message scrubbing; unit tests prove values never reach output or the environment.
- Provenance stamp for results files (commit, clean/dirty tree, time, seeds, snapshot date).
- Feasibility spikes for the BigQuery sandbox, BigQuery ML, Dataform CLI, openFDA, and Gemini, with a
  guard that stops if DML is not rejected (that would mean billing is linked).
- Dataform project with one spike table and assertions; Next.js static-export site placeholder with
  design tokens and dark mode.
- CI: Python lint/type/test, Dataform compile, site lint/build.
- Docs: CLAUDE.md, requests ledger, responsible use, security policy, deviations, numbers trace.
- Feasibility results (`results/feasibility.json`, `docs/feasibility.md`): all 8 spikes pass in the
  sandbox project. DML is blocked (403, billing not enabled), objects expire after 60 days, CTAS
  works, BigQuery ML ARIMA_PLUS and ML.DETECT_ANOMALIES work, Dataform 3.1.5 runs one table with
  assertions, and the openFDA and Gemini keys return HTTP 200.
- ADR 0001 (BigQuery sandbox, Dataform core, BigQuery ML; full-refresh write pattern).
- Deviations D-001 to D-004.
