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
| R-001.2 | Phase 2 — ingestion | pending | |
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
