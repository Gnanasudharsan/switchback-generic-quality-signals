# Switchback

[![Live site](https://img.shields.io/badge/live%20site-switchback--signals.vercel.app-0f6e6e)](https://switchback-signals.vercel.app)
[![CI](https://github.com/Gnanasudharsan/switchback-generic-quality-signals/actions/workflows/ci.yml/badge.svg)](https://github.com/Gnanasudharsan/switchback-generic-quality-signals/actions/workflows/ci.yml)
[![Refresh check](https://github.com/Gnanasudharsan/switchback-generic-quality-signals/actions/workflows/refresh.yml/badge.svg)](https://github.com/Gnanasudharsan/switchback-generic-quality-signals/actions/workflows/refresh.yml)

**Real-world quality signals for generic drugs, from the way patients actually use them.**

**Live site: <https://switchback-signals.vercel.app>** · CDS Hooks demo service:
<https://switchback-cds-hooks.vercel.app/cds-services> (synthetic data only)

![Tour of the live site: home, backtest, Signal Lab and recall drill pages](docs/img/demo.gif)

> Every signal is a signal for review, not evidence of a quality defect. No real patient data is used.
> Behavioral scores exist only for fictional manufacturers. FAERS reports do not establish causation.
> Not medical advice. See [docs/responsible-use.md](docs/responsible-use.md).

## Why

Generic drugs are made by many manufacturers. When one manufacturer's version has a quality problem,
patients often notice before any recall: they stop it, get switched back, need add-on medication, or
end up in the ER. Pharmacies and health plans hold the dispensing data that shows this, but nothing
combines those behavioral signals with public FDA regulatory evidence to support purchasing,
coverage and recall-response decisions.

Switchback is an open, reproducible attempt to do that, built to be checked rather than believed:

1. **Behavioral signals** (synthetic members, fictional manufacturers only): switchback, early
   discontinuation, add-on therapy, and ER/inpatient use, separating pharmacy-driven switches
   (price, stockouts) from patient-driven ones.
2. **Regulatory signals** (real public FDA data): recalls, warning letters, import alerts, inspection
   outcomes, and adverse event report counts by manufacturer, each linked to its FDA source.
3. **An early-warning score** per drug-manufacturer product, with uncertainty, flagged *for review*.
4. **Recall response**: affected synthetic members and pharmacies, same-TE-code alternatives, and
   plain-language multilingual outreach drafts that wait for human approval.
5. **A pre-registered historical backtest**: did any public signal rise before real past recalls?

## Results

Every number below comes from a results file in this repo (with git commit, clean-tree flag and
data snapshot date) and is traced in [docs/numbers-trace.md](docs/numbers-trace.md).

| Question | Answer | Source |
|---|---|---|
| Did public signals rise before real recalls? (pre-registered, 684 Class I/II recalls of multisource oral solid generics, 2014–2024) | **No detectable early signal.** The composite of five signals fired before 14.3% of recalls (95% CI 11.9–17.2) and for 15.3% of matched products without a recall (13.8–17.0): Δ −1.0 points (−7.4 to 6.0), permutation p = 0.528. Unchanged in all 26 sensitivity analyses. | [backtest results](docs/backtest-results.md), `results/backtest/primary.json` |
| Can behavioral methods find a planted defect without false alarms? (Monte Carlo, 4,500 replicates, synthetic) | **Only the Cox comparison against concurrent manufacturers** passes the pre-specified 20% family-wise false-alarm rule: 11.6% (9.6–13.8). It detects a relative risk of 2 in 47–88% of replicates at 20,000+ members and RR 3 in 90–100%. CUSUM/MaxSPRT, empirical Bayes, the self-controlled design and the composite all fail that rule; the composite misses its 80% detection target. | [simulation results](docs/simulation-results.md), `results/simulation/v2/evaluation.json` |
| How well does the warning-letter extractor match FDA's own cited regulations? (510 held-out letters) | End-to-end micro precision 80.4% (77.8–82.8), recall 72.2% (69.4–74.8); 22% of letters are rejected because a quoted piece of evidence was not verbatim. | [evaluation](docs/warning-letter-evaluation.md), `results/warning_letter_extraction_eval.json` |
| How well are firm names resolved across FDA sources? (held-out identifier matches) | Pairwise precision 0.864 (0.792–0.935), recall 0.520 (0.392–0.776). Precision is favored: a false link would attach another company's record. | [ADR 0004](docs/adr/0004-firm-entity-resolution.md), `results/entity_resolution.json` |
| How fast is a recall response? (synthetic demo) | 1,132 affected members and 45 pharmacies listed in 0.01 s, with 3 same-TE-code alternatives; 1,132 outreach drafts queued for human approval. | [recall response](docs/recall-response.md), `results/recall/demo_response.json` |
| Do the standards pieces work? | FHIR R4 bundle: 61/61 resources created on HAPI FHIR 9.0.0, 40/40 references resolve. CDS Hooks: the public sandbox shows the expected card. | `results/recall/fhir_hapi_roundtrip.json`, `results/deploy/cds_sandbox_check.json` |

## Architecture

```mermaid
flowchart LR
  subgraph Public["Public FDA and NLM data (real)"]
    A1[openFDA recalls, NDC, FAERS counts, labels]
    A2[Warning letters, import alerts, inspections]
    A3[Orange Book, RxNorm, Medicaid SDUD]
  end
  subgraph Local["Local Python pipeline (uv, Typer)"]
    B1[Ingest: cache, validate, stage]
    B2[Firm resolution]
    B3[Warning-letter extraction<br/>local LLM, quote-verified]
    B4[Synthetic members<br/>Synthea + dispensing simulator]
    B5[Signals and backtest<br/>EB, CUSUM, MaxSPRT, Cox]
  end
  subgraph BQ["BigQuery sandbox ($0)"]
    C1[raw_* tables]
    C2[Dataform: staging, intermediate, marts<br/>+ assertions]
  end
  subgraph Out["Outputs"]
    D1[results/*.json<br/>with provenance]
    D2[Next.js static site<br/>Vercel]
    D3[CDS Hooks + FHIR demo<br/>Vercel function]
    D4[Looker Studio report<br/>public marts only]
  end
  A1 & A2 & A3 --> B1 --> C1 --> C2
  B1 --> B2 --> C1
  B1 --> B3 --> C1
  C2 --> B5
  B4 --> B5 --> D1
  B4 --> D3
  D1 -->|switchback export-site| D2
  C2 --> D4
  E[GitHub Actions: CI + weekly<br/>expiry and freshness check, WIF] -.-> C1
```

Synthetic member data never leaves the local machine and is never loaded into BigQuery.

## Stack

| Layer | Choice |
|---|---|
| Warehouse | Google BigQuery **sandbox** (no billing): batch loads, `CREATE OR REPLACE TABLE` only, 60-day table expiry |
| SQL modeling | Dataform core CLI: 35 tables with 84 assertions |
| Python | 3.12, uv, Typer, Pydantic v2, pandas, statsmodels, lifelines, scikit-learn |
| Signal methods | Disproportionality (BCPNN-type shrinkage information component; MGPS empirical Bayes), CUSUM, MaxSPRT, Cox, self-controlled design; oracles in [ADR 0002](docs/adr/0002-disproportionality-and-sequential-test-oracles.md) |
| Language models | Local `qwen3:14b` for warning-letter extraction and outreach drafts, behind a provider-agnostic wrapper with cached, structured outputs |
| Standards | FHIR R4 (validated on HAPI FHIR), CDS Hooks 2.0 (FastAPI) |
| Site | Next.js static export, TypeScript, Tailwind, on Vercel; every number read from exported JSON |
| Quality | ruff, mypy (strict), pytest, Dataform assertions, eslint, prettier, Playwright, Lighthouse |
| Ops | GitHub Actions CI; weekly read-only refresh check through Workload Identity Federation (no keys) |

Why each choice, and what changed: [ADRs](docs/adr/), [feasibility](docs/feasibility.md),
[deviations](docs/deviations.md).

## Data sources

| Source | Used for | Access |
|---|---|---|
| openFDA drug enforcement | Recalls (class, reason, firm, dates) | bulk export |
| openFDA FAERS | Adverse event report **counts** by firm and product (aggregate queries only) | API counts and bulk export |
| openFDA NDC directory, drug labels; DailyMed SPL | Product identity, labelers, establishments | bulk export, API |
| FDA warning letters | Letter listing and text of CDER drug-quality letters | fda.gov (robots-compliant, 30-second crawl delay) |
| FDA import alerts 66-40, 99-32 | Red-list additions | saved by hand (site blocks automated clients) |
| FDA inspection classifications | Inspection outcomes | Data Dashboard export, saved by hand |
| Orange Book | Therapeutic-equivalence (TE) codes | data files |
| RxNorm / RxNav | Ingredients, dose forms, NDC history | REST API |
| Medicaid State Drug Utilization Data | Manufacturer market share | CSV, filtered to study molecules before loading |
| Synthea + own simulator | Synthetic members, fills and defects | generated locally |

Details, row counts and snapshot dates: [docs/data-catalog.md](docs/data-catalog.md).

## Recall drill

The [recall drill](https://switchback-signals.vercel.app/recall-drill/) runs a synthetic recall
against 19,984 synthetic members: it lists affected members and pharmacies, offers same-TE-code
alternatives, and queues plain-language outreach ("talk to your pharmacist or prescriber") in four
languages, every draft marked pending human approval. Non-English templates are labeled
"unreviewed translation - demo only, not for member use" until a fluent reviewer checks them.
The same logic answers CDS Hooks `order-select` calls and builds a FHIR R4 bundle.

## Responsible use

- No real patient data, ever. Member-level data is synthetic.
- Real manufacturers appear only with factual public FDA records, each linked to its source.
- Behavioral scores are computed only for fictional manufacturers (for example "Halden Labs").
- Signals are for review, not evidence of a quality defect; FAERS counts do not establish causation.
- Not medical advice; outreach drafts need human approval.

Full text: [docs/responsible-use.md](docs/responsible-use.md).

## Limitations

- **The backtest found no early signal.** Public data alone did not rise before recalls more often
  than for matched products. The signal S5 (regulatory actions) looked informative, but part of its
  difference is built into control selection; it is not presented as validated.
- **Behavioral results are simulated.** They show which methods can control false alarms on data
  with known planted defects, not how they behave on real dispensing data.
- **Firm resolution favors precision over recall**, so some records of the same firm stay unlinked.
- **FAERS is aggregate-only** here: no case-level attribution, and some sensitivity analyses could
  not be run (D-009).
- **Two sources need manual downloads**, so the data refresh is local; the scheduled job only warns
  about table expiry and reports newer public data ([ADR 0008](docs/adr/0008-scheduled-refresh.md)).
- **The sandbox deletes tables after 60 days.** Every pipeline rebuilds from scratch
  ([runbook](docs/runbook.md)).

## Reproduce

From committed results, in three commands (no cloud account needed):

```bash
make setup   # Python (uv) and site dependencies
make test    # unit tests, no network
make site    # build the static site from the exported JSON in site/public/data
```

The full pipeline (ingest, `make models`, `make backtest`, `make simulate`, `make evaluate`,
`make export`) needs a Google Cloud project with **no billing account** (BigQuery sandbox) and
the local data cache; see [docs/runbook.md](docs/runbook.md). Keys go in
`~/.switchback/keys.env` (see `.env.example`), never in the repo; `make doctor` prints key names only.

## Roadmap

- A fluent review of the Spanish, Vietnamese and Chinese outreach templates.
- Real dispensing data under a data use agreement, to test the Cox method outside simulation.
- Case-level FAERS access, to run the sensitivity analyses that aggregate counts cannot support.
- Scripted access to the two manual sources if FDA publishes stable download URLs, which would
  allow a fully scheduled data refresh.

## Status

| Phase | Name | Status |
|---|---|---|
| 0 | Foundation and feasibility spikes | **done** ([feasibility](docs/feasibility.md)) |
| 1 | Landscape, literature, pre-registered protocol | **done** ([protocol](docs/protocol.md), tag `protocol-v1`) |
| 2 | Ingestion | **done** ([data catalog](docs/data-catalog.md), [failed steps](docs/phase-2-failed-steps.md)) |
| 3 | Identity resolution and Dataform models | **done** ([ADR 0004](docs/adr/0004-firm-entity-resolution.md), [ADR 0005](docs/adr/0005-dataform-model-layers.md), [failed steps](docs/phase-3-failed-steps.md)) |
| 4 | Warning-letter extraction (auto-evaluated) | **done** ([evaluation](docs/warning-letter-evaluation.md#results-frozen-prompt-v4), [ADR 0006](docs/adr/0006-warning-letter-extraction.md), [failed steps](docs/phase-4-failed-steps.md)) |
| 5 | Historical backtest | **done** (tag `phase-5`; [results](docs/backtest-results.md), [tables](docs/backtest-results-tables.md), [event index](docs/backtest-event-index.md), [failed steps](docs/phase-5-failed-steps.md)) |
| 6 | Synthetic members and behavioral signals | **done** (tag `phase-6`; [results](docs/simulation-results.md), [plan v2](docs/simulation-plan-v2.md), [failed steps](docs/phase-6-failed-steps.md)) |
| 7 | Recall response, FHIR, CDS Hooks, AI drafts | **done** (tag `phase-7`; [write-up](docs/recall-response.md)) |
| 8 | Website, dashboard, deployment | **deployed, pending owner review** (no tag yet): [live site](https://switchback-signals.vercel.app); CDS Hooks demo ([ADR 0007](docs/adr/0007-cds-hooks-demo-hosting.md)); Playwright and Lighthouse on production ([results](results/deploy/)); Looker Studio report: [click-steps](docs/looker-studio.md), link pending |
| 9 | Hardening, docs, release | **in progress**: scheduled refresh check ([ADR 0008](docs/adr/0008-scheduled-refresh.md)), README, blog post, interview guide |

## Docs

[Responsible use](docs/responsible-use.md) · [Landscape](docs/landscape.md) ·
[Literature](docs/literature.md) · [Backtest protocol](docs/protocol.md) ·
[Feasibility](docs/feasibility.md) · [Runbook](docs/runbook.md) · [ADRs](docs/adr/) ·
[Deviations](docs/deviations.md) · [Numbers trace](docs/numbers-trace.md) ·
[Blog post](docs/blog-post.md) · [Interview guide](docs/interview-guide.md) ·
[Requests ledger](docs/requests.md) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md)

## License

MIT © Gnanasudharsan Ashokumar
