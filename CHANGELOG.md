# Changelog

All notable changes are recorded here. Format: [Keep a Changelog](https://keepachangelog.com/);
phases are tagged `phase-N`.

## [Unreleased]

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
