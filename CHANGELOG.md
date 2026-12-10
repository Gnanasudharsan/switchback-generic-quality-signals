# Changelog

All notable changes are recorded here. Format: [Keep a Changelog](https://keepachangelog.com/);
phases are tagged `phase-N`.

## [Unreleased]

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
