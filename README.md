# Switchback

[![Live site](https://img.shields.io/badge/live%20site-switchback--signals.vercel.app-0f6e6e)](https://switchback-signals.vercel.app)
[![CI](https://github.com/Gnanasudharsan/switchback-generic-quality-signals/actions/workflows/ci.yml/badge.svg)](https://github.com/Gnanasudharsan/switchback-generic-quality-signals/actions/workflows/ci.yml)

**Real-world quality signals for generic drugs, from the way patients actually use them.**

**Live site: <https://switchback-signals.vercel.app>** · CDS Hooks demo service:
<https://switchback-cds-hooks.vercel.app/cds-services> (synthetic data only)

Generic drugs are made by many manufacturers. When one manufacturer's version has a quality problem,
patients often notice before any recall: they stop it, get switched back, need add-on medication, or
end up in the ER. Pharmacies and health plans hold the dispensing data that shows this, but nothing
combines those behavioral signals with public FDA regulatory evidence to support purchasing decisions,
coverage decisions, and fast recall response.

Switchback is an open, reproducible attempt to do that, built to be checked rather than believed:

1. **Behavioral signals** (synthetic members, fictional manufacturers only): switchback, early
   discontinuation, add-on therapy, and ER/inpatient use, separating pharmacy-driven switches
   (price, stockouts) from patient-driven ones.
2. **Regulatory signals** (real public FDA data): recalls, warning letters, import alerts, inspection
   outcomes, and adverse event report counts by manufacturer.
3. **An early-warning score** per drug-manufacturer product, with uncertainty, flagged *for review*.
4. **Recall response**: affected synthetic members and pharmacies, same-TE-code alternatives, and
   plain-language multilingual outreach drafts for human approval.
5. **A pre-registered historical backtest**: did any public signal rise before real past recalls?
   "No early signal" is a valid, reportable outcome.

> Every signal is a signal for review, not evidence of a quality defect. No real patient data is used.
> Not medical advice. See [docs/responsible-use.md](docs/responsible-use.md).

## Status

| Phase | Name | Status |
|---|---|---|
| 0 | Foundation and feasibility spikes | **done** ([feasibility](docs/feasibility.md)) |
| 1 | Landscape, literature, pre-registered protocol | **done** ([protocol](docs/protocol.md), tag `protocol-v1`) |
| 2 | Ingestion | **done** ([data catalog](docs/data-catalog.md), [failed steps](docs/phase-2-failed-steps.md)) |
| 3 | Identity resolution and Dataform models | **done** ([data catalog: Phase 3 models](docs/data-catalog.md#phase-3-models-identity-and-marts), [ADR 0004](docs/adr/0004-firm-entity-resolution.md), [ADR 0005](docs/adr/0005-dataform-model-layers.md), [failed steps](docs/phase-3-failed-steps.md)) |
| 4 | Warning-letter extraction (auto-evaluated) | **done** ([evaluation](docs/warning-letter-evaluation.md#results-frozen-prompt-v4), [ADR 0006](docs/adr/0006-warning-letter-extraction.md), [failed steps](docs/phase-4-failed-steps.md)) |
| 5 | Historical backtest | **done** (tag `phase-5`): no detectable early signal ([results](docs/backtest-results.md), [tables](docs/backtest-results-tables.md), [event index](docs/backtest-event-index.md), [failed steps](docs/phase-5-failed-steps.md)); D-026 corrected S4 reported post hoc (D-031) |
| 6 | Synthetic members and behavioral signals | **done** (tag `phase-6`): only Cox passes the 20% family-wise false-alarm rule; plan v2 ([results](docs/simulation-results.md), [v2 tables](docs/simulation-results-tables-v2.md), [plan v2](docs/simulation-plan-v2.md), [failed steps](docs/phase-6-failed-steps.md)) |
| 7 | Recall response, FHIR, CDS Hooks, AI drafts | **done** (tag `phase-7`; synthetic data only; public CDS Hooks sandbox test in Phase 8; [write-up](docs/recall-response.md)): recall-response CLI and API, synthetic FHIR R4 bundle (validated and loaded on a local HAPI FHIR server, [round trip](results/recall/fhir_hapi_roundtrip.json)), CDS Hooks service, guardrailed outreach drafts ([demo results](results/recall/demo_response.json)) |
| 8 | Website, dashboard, deployment | **deployed, pending owner review** (no tag): [live site](https://switchback-signals.vercel.app) with every number read from exported JSON; CDS Hooks demo on Vercel ([ADR 0007](docs/adr/0007-cds-hooks-demo-hosting.md)), public sandbox check passed; Playwright 44/44 and Lighthouse 100 on production ([results](results/deploy/)); Looker Studio report: [owner click-steps](docs/looker-studio.md) |
| 9 | Hardening, docs, release | not started |

**Phase 5 headline** (`results/backtest/primary.json`): across 684 real Class I/II recalls of
multisource oral solid generics (2014–2024), the composite of five public signals fired before
14.3% of recalls (95% CI 11.9–17.2) and for 15.3% of matched products without a recall
(13.8–17.0): Δ −1.0 points (−7.4 to 6.0), **no detectable early signal**. A post-hoc corrected
S4 for a bug found after the results (D-026) does not change this (Δ +1.8, −4.1 to 8.6). S5's
apparent advantage is partly built into control selection and disappears in a post-hoc
comparison without that asymmetry; S5 is not a validated signal. The 17-week lead time is
conditional on the 98 recalls that hit and is not evidence of general early warning. Signals are for review,
not evidence of a quality defect; FAERS reports do not establish causation. Phase 4 scores are in
`results/` (see the evaluation write-up).

**Phase 6** (`results/simulation/v2/evaluation.json`, plan v2; synthetic data, fictional manufacturers only): after fixing a simulator start-up bug (D-030), only the Cox comparison against concurrent manufacturers passes the 20% family-wise false-alarm rule (11.6% of no-defect replicates, 95% CI 9.6–13.8); it detects RR 2 defects in 47–88% of replicates at 20,000+ members and RR 3 in 90–100%. The composite alarms in 74% of no-defect replicates and misses the 80% acceptance target. Every number here is generated from a results file
in this repo and traced in [docs/numbers-trace.md](docs/numbers-trace.md).

## Stack

| Layer | Choice |
|---|---|
| Warehouse | Google BigQuery **sandbox** (no billing): batch loads, `CREATE OR REPLACE TABLE` only |
| SQL modeling | Dataform core CLI (tables + assertions) |
| Time-series ML | BigQuery ML `ARIMA_PLUS` + `ML.DETECT_ANOMALIES` |
| Python | 3.12, uv, Typer, Pydantic v2, statsmodels, lifelines, ruptures, scikit-learn |
| AI | Gemini (free tier) behind a provider-agnostic wrapper, structured outputs, cached |
| Standards | FHIR R4 (HAPI FHIR), CDS Hooks (FastAPI) |
| Site | Next.js static export, TypeScript, Tailwind, on Vercel |

Feasibility of each choice in the sandbox is recorded in [docs/feasibility.md](docs/feasibility.md).

## Develop

```bash
make setup        # uv sync + site npm ci
make doctor       # checks prerequisites; prints key NAMES only
make test lint
```

Keys go in `~/.switchback/keys.env` (see `.env.example`), never in the repo. BigQuery needs a Google
Cloud project **with no billing account linked** (sandbox) and Application Default Credentials:

```bash
gcloud auth application-default login --scopes=https://www.googleapis.com/auth/cloud-platform
make feasibility  # proves sandbox mode, BigQuery ML and Dataform; writes results/feasibility.json
```

## Docs
[Responsible use](docs/responsible-use.md) · [Landscape](docs/landscape.md) ·
[Literature](docs/literature.md) · [Backtest protocol](docs/protocol.md) · [Feasibility](docs/feasibility.md) ·
[ADRs](docs/adr/) · [Deviations](docs/deviations.md) · [Requests ledger](docs/requests.md) ·
[Security](SECURITY.md) · [Changelog](CHANGELOG.md)

## License
MIT © Gnanasudharsan Ashokumar
