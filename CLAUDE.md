# CLAUDE.md — Switchback

Condensed working spec. **Re-read this file and `docs/requests.md` at every session start and after
any context compaction.** The ledger in `docs/requests.md` is the source of truth for what was asked.

## Product
**Switchback** (repo `switchback-generic-quality-signals`) — *Real-world quality signals for generic
drugs, from the way patients actually use them.* Owner: Gnanasudharsan Ashokumar.

Generic drugs come from many manufacturers. Patients often notice a bad batch before a recall: they
stop it, get switched back, need add-on therapy, or visit the ER. Switchback combines:
1. **Behavioral signals (synthetic members only):** switchback, early discontinuation, add-on therapy,
   ER/inpatient use by manufacturer; pharmacy-driven vs patient-driven switches separated.
2. **Regulatory signals (real public data):** recalls, warning letters, import alerts, inspections,
   FAERS report counts by manufacturer.
3. **Early-warning score** per drug-manufacturer product, with uncertainty, flagged *for review*.
4. **Recall response:** affected synthetic members/pharmacies, same-TE-code alternatives, multilingual
   outreach drafts for human approval.
5. **Real-data historical backtest:** did public signals rise before real recalls, and by how much?

Audience bar: a pharmacy-quality director, a PBM data scientist and a staff engineer all trust it.
Rigor and honesty over flashy claims. **$0 budget.**

## Non-negotiable rules
- No real patient data, ever. Member-level data is synthetic only.
- Real manufacturers appear only with public factual regulatory records, each linked to its FDA
  source. FAERS caveat always shown: reports do not establish causation.
- Behavioral scores ONLY on synthetic data with FICTIONAL manufacturers ("Halden Labs", "Mireva
  Pharma"). Never attach a behavioral score to a real manufacturer.
- Every signal is labeled "signal for review, not evidence of a quality defect". No accusatory language.
- Not medical advice. Outreach says "talk to your pharmacist or prescriber"; human approval required.
- Neutral, factual tone. Respect source terms, rate limits, robots.txt; cache everything.
- Full text: `docs/responsible-use.md`; short version on the site.

## Stack (locked unless the owner approves a change; log changes as ADRs)
- Python 3.12 + uv; Typer CLI `switchback`; Pydantic v2 for configs and records.
- BigQuery **sandbox** (no billing): batch load jobs only, `CREATE OR REPLACE TABLE` only, no
  MERGE/INSERT/UPDATE/streaming, no incremental models; tables expire (60 days) so every pipeline is
  fully re-runnable. See `docs/feasibility.md`.
- Dataform core CLI (`@dataform/cli`, pinned in Makefile), table actions + assertions only.
  If Dataform fails in sandbox → ask before switching to dbt-bigquery.
- BigQuery ML ARIMA_PLUS + ML.DETECT_ANOMALIES (fallback statsmodels/ruptures via ADR).
- pandas/Polars, statsmodels, lifelines, ruptures, scikit-learn; empirical Bayes disproportionality
  (MGPS/BCPNN, tested against published examples); CUSUM and MaxSPRT.
- Gemini (free tier) behind a provider-agnostic wrapper; Pydantic structured output; disk cache;
  backoff. Keys read from `~/.switchback/keys.env` inside the process — never printed or logged.
- Synthea + own dispensing simulator; FHIR R4 (HAPI in Docker); CDS Hooks (FastAPI).
- Site: Next.js App Router + TS + Tailwind, static export, JSON snapshots, Vercel. Looker Studio
  report on public tables. CDS Hooks demo on a Hugging Face Space.
- CI: GitHub Actions. Scheduled refresh via Workload Identity Federation if feasible, else manual.
- Quality: ruff, mypy (strict), pytest, sqlfluff (BigQuery), eslint, prettier, pre-commit,
  Playwright, Lighthouse.

## Data sources (verify terms before use)
openFDA enforcement, FAERS (count/aggregation queries only), NDC directory, drug labels; DailyMed
SPL; FDA warning letters; FDA import alerts; FDA inspection classifications; Orange Book; RxNorm/
RxNav; Medicaid SDUD (filter locally to study molecules BEFORE loading). Synthetic: Synthea + simulator.

## Git and GitHub
- Commit only as the existing git identity; never change `git config user.*`.
- **No AI attribution anywhere** (no Co-Authored-By, "Generated with…", Claude-Session) in commits,
  PRs, tags, releases, docs, code. Local `.git/hooks/commit-msg` strips such lines (not committed).
- Conventional commits, small and logical. MIT license.
- End of each phase: update README status, CHANGELOG, `docs/requests.md`; commit
  `chore(release): complete phase N — <name>`; tag `phase-N`; push with tags; confirm CI green.
- Never commit secrets, raw large data, or caches. `set -o pipefail` in every pipeline; never
  silence `git commit` output; check exit codes. No force-push/history rewrite without approval.

## How to work
- Each phase: short plan → execute → acceptance checks → commit/tag/push → STOP and print
  (a) what was built, (b) measured results with uncertainty, (c) USER ACTION REQUIRED,
  (d) next phase. Wait for the owner to type "continue".
- `docs/deviations.md`: every bug, fix, method change, correction (D-001…) with commit.
- `docs/adr/`: an ADR for every meaningful choice.
- Pre-registration: `docs/protocol.md` committed and tagged `protocol-v1` BEFORE any outcome data
  is examined. Later changes go to deviations first.
- Every published number comes from a results file; `docs/numbers-trace.md` maps each one.
- Results files record git commit, clean/dirty tree, data snapshot date, source versions, seeds
  (`switchback/provenance.py`).
- Long jobs: progress from files on disk; completion markers; analysis refuses incomplete outputs.
- Ask before: spending money, adding billing, deleting cloud resources, rewriting history,
  contacting third parties. If a secret is pasted in chat: tell the owner to rotate it; don't use it.
- Code must be explainable in an interview: clear names, docstrings, no clever one-liners.

## Phases
0 Foundation + feasibility spikes · 1 Landscape, literature, pre-registered protocol ·
2 Ingestion · 3 Identity resolution + Dataform models · 4 Warning-letter extraction (auto-evaluated
against cited 21 CFR sections) · 5 Historical backtest (per protocol-v1) · 6 Synthetic members +
behavioral signals + Monte Carlo evaluation · 7 Recall response, FHIR, CDS Hooks, AI drafts ·
8 Website, dashboard, deploy · 9 Hardening, docs, v1.0.0 release.
Full phase text and acceptance criteria: `docs/requests.md` R-001.

## Layout
```
switchback/{cli,ingest,identity,extract,signals,backtest,simulate,fhir,cdshooks,exports}/
switchback/config.py        keys.env parsing (SecretStr, names-only reporting)
switchback/provenance.py    provenance stamp for every results file
switchback/feasibility.py   Phase 0 spikes
dataform/  site/  sim/  docs/  tests/  infra/  results/  .github/workflows/
```

## Commands
`make setup` · `make doctor` · `make feasibility` · `make test` · `make lint` · `make site`
