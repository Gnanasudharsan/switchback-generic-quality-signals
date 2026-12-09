# Requests ledger

Every instruction from the owner, with status and the commit that satisfies it.
Status: `done` · `in progress` · `pending` · `blocked (reason)`.

## R-001 — Build Switchback (master spec), 2026-12-01

The full spec was given in the first session: product definition (section 0), safety/legal/honesty
rules (1), locked stack (2), data sources (3), git/GitHub rules (4), working method (5), phases 0–9
with acceptance criteria (6), and the start instruction (7). `CLAUDE.md` holds the condensed version.

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-001.0a | Show git identity, gh auth, gcloud project, keys.env variable names, Phase 0 plan | done (in session) | — |
| R-001.0b | Install local commit-msg hook stripping AI attribution (not committed) | done | (local only) |
| R-001.0c | Repo layout, Makefile targets, CI (lint, tests, Dataform compile, site build) | done | phase-0 |
| R-001.0d | CLAUDE.md, requests.md, responsible-use.md, SECURITY.md, README, CHANGELOG, LICENSE | done | phase-0 |
| R-001.0e | Feasibility spikes: dataset, load, CTAS, DML blocked, expiration, BQML ARIMA_PLUS + DETECT_ANOMALIES, Dataform run, openFDA + Gemini status codes; docs/feasibility.md + ADR 0001 | done: all 8 spikes pass (docs/feasibility.md, ADR 0001) | phase-0 |
| R-001.0f | Create public GitHub repo with description + topics; commit, tag phase-0, push, CI green | done | phase-0 |
| R-001.1 | Phase 1 — landscape, literature, pre-registered protocol (tag protocol-v1) | done: landscape 21 sources, literature 45, protocol tagged before outcome data | protocol-v1, phase-1 |
| R-001.2 | Phase 2 — ingestion | in progress (see R-005) | |
| R-001.3 | Phase 3 — identity resolution + Dataform models | pending | |
| R-001.4 | Phase 4 — warning-letter extraction, auto-evaluated | pending | |
| R-001.5 | Phase 5 — historical backtest | pending | |
| R-001.6 | Phase 6 — synthetic members + behavioral signals | pending | |
| R-001.7 | Phase 7 — recall response, FHIR, CDS Hooks, AI drafts | pending | |
| R-001.8 | Phase 8 — website, dashboard, deployment | pending | |
| R-001.9 | Phase 9 — hardening, docs, v1.0.0 | pending | |

## R-002 — Use a new no-billing GCP project for the sandbox, 2026-12-01

The gcloud default project (`switchback-ga-123456`) does not exist for the active account. The owner
first chose `aiengineer-516423`; it has billing linked, so it is not a sandbox. The owner then chose
to create a new project with no billing account. Status: **done**. `switchback-sbx-12012012`, billing
verified off, DML verified blocked. Commit: phase-0.

## R-003 — Keys pasted in chat must be rotated, not used, 2026-12-01

Under the working rules, keys pasted in chat are never used. The owner rotated the openFDA key,
Gemini key and Hugging Face token. Before any API call, the new values were checked to differ from
the pasted ones (hash comparison, values never printed). Status: **done** (D-004). Commit: phase-0.

## R-004 — Start setup from scratch, 2026-12-07

The owner asked for a clean, ordered setup checklist: gcloud project, Application Default
Credentials, new keys, and the keys file. Status: **done** (given in session; captured in README
"Develop" and `docs/feasibility.md`).

## R-005 — Ingest manual files; explain failed steps; visible progress; log running steps, 2026-12-09

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-005.1 | Ingest the hand-saved inspections spreadsheet and import alerts 66-40 / 99-32 | done: inspections 347,201 rows, Red List 576 firms (476 on 66-40, 100 on 99-32), 0 rejected. The import-alert parser was rewritten for the real page layout (no FEI numbers are shown) | phase-2 |
| R-005.2 | Explain each "failed" background step; confirm nothing committed or cached is affected | done: every failure (exit 144) was a run I stopped on purpose, to restart with a fix (concurrency, memory, dropped FAERS series, slow parser). None had reached a commit or a manifest write. Checked: 24,310 cache entries, 0 corrupt (SHA-256 re-verified), no orphan files, no partial SDUD extract. Cache writes are now atomic | phase-2 |
| R-005.3 | Unbuffered logs, and progress reported from files on disk | done: `make ingest` sets `PYTHONUNBUFFERED=1`; `switchback ingest-status` (`make ingest-status`) counts finished requests in the HTTP cache | phase-2 |
| R-005.4 | Log which steps are still running and when they should finish | see below | |

### Long-running steps (status at 2026-12-09 14:05 EST)

RxNorm is **not** running: it finished at about 13:43 EST (5 tables, 0 rejected rows).

| Step | Progress (from `switchback ingest-status`) | Measured rate | Expected finish (EST) |
|---|---|---|---|
| FAERS count queries (`openfda_faers`) | 3,996 / 52,166 (8%) | about 200 per minute (openFDA allows 240) | about 18:10 |
| Labels + DailyMed (`labels`, runs after FAERS in the same process) | not started | — | about 19:00 |
| Warning-letter full text (`fda_warning_letters`) | 104 / 638 (16%) | 1 per 30 s (fda.gov Crawl-delay) | about 18:35 |

The finish times are estimates from the measured rates; the step is done only when the source
appears as complete in `data/MANIFEST.json`.
