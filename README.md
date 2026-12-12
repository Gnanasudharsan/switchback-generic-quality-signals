# Switchback

**Real-world quality signals for generic drugs, from the way patients actually use them.**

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
| 4 | Warning-letter extraction (auto-evaluated) | **complete, pending owner review** (not tagged; [evaluation](docs/warning-letter-evaluation.md#results-frozen-prompt-v4), [ADR 0006](docs/adr/0006-warning-letter-extraction.md), [failed steps](docs/phase-4-failed-steps.md)) |
| 5 | Historical backtest | not started |
| 6 | Synthetic members and behavioral signals | not started |
| 7 | Recall response, FHIR, CDS Hooks, AI drafts | not started |
| 8 | Website, dashboard, deployment | not started |
| 9 | Hardening, docs, release | not started |

No results are published yet; Phase 4 scores are in `results/` and await owner review. Every number that appears here later is generated from a results file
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
