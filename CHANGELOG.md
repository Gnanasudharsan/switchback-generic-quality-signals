# Changelog

All notable changes are recorded here. Format: [Keep a Changelog](https://keepachangelog.com/);
phases are tagged `phase-N`.

## [Unreleased]

### Phase 0 — Foundation and feasibility spikes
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
