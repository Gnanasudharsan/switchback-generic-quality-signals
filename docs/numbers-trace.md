# Numbers trace

Every number shown on the website, in the README, or in the blog post maps to a results file and the
script or query that produced it. Numbers that are not in this table must not be published.

| Number | Where shown | Results file | Produced by |
|---|---|---|---|
| Phase 4 test-set scores (end-to-end and accepted-only micro/macro, strict, per category, Wilson 95% intervals) | `docs/warning-letter-evaluation.md` (Results) | `results/warning_letter_extraction_eval.json` | `switchback evaluate-letters --set test --prompt v4` |
| Phase 4 dev-set scores, same format | `docs/warning-letter-evaluation.md` (Results) | `results/warning_letter_dev_eval_v4.json` | `switchback evaluate-letters --set dev --prompt v4` |
| Quote-verification rejection rates, failure types, cut-off counts | `docs/warning-letter-evaluation.md` (Results) | same two files, `quote_verification` | same commands (cached responses only) |
| Extraction rows loaded (dev 128, test 510; accepted/rejected) | `docs/data-catalog.md` (Phase 4) | `results/letter_extractions_build.json` | `switchback load-extractions`, then the `extract` Dataform tag |
| Model build after the load (35 tables, 84 assertions) | `docs/data-catalog.md` (Phase 4) | `results/models_build.json` | `make models` |
| Phase 5 backtest: composite and per-signal hit rates, Δ with bootstrap CI, permutation and Holm p, lead times, false alarms, MDE, decisions | `docs/backtest-results.md`, `docs/backtest-results-tables.md`, README | `results/backtest/primary.json` | `switchback backtest` at tag `analysis-v1.1` (commit 0d9ddb1); tables by `infra/audit/backtest_report.py` |
| Phase 5 sensitivity analyses (SA1–SA14, recall sets, 37/22 exclusions), conclusion changes, sham-date comparison, DSC ingredient count | `docs/backtest-results.md`, `docs/backtest-results-tables.md` | `results/backtest/sensitivity.json`; required analyses also in `results/backtest/primary.json` (`required`) | same run |
| Phase 5 unit-level results, event index and timeline charts | `docs/backtest-event-index.md`, `results/backtest/timelines/` | `results/backtest/units_primary.json` | same run; index by `infra/audit/backtest_report.py` |
| D-026 S4 share-series counts and post-hoc S4 hit rates among units with a share series | `docs/backtest-results.md`, `docs/deviations.md` (D-026) | `results/backtest_s4_share_coverage.json` | `infra/audit/backtest_s4_share_coverage.py` |
| DSC counts per year 2012–2024 and DSCs matched to study ingredients | `docs/backtest-results.md` (SA3) | `results/dsc_coverage.json`, `results/dsc_ingredient_matches.json` | `infra/scripts/ingest_dsc.py` |

| Phase 6 acceptance (composite detection at RR ≥ 2, ≥ 20,000 members, low churn), no-defect family-wise false alarms per method, false alarms per cell-year, switch-classification sensitivity and specificity, failure-region counts, per-scenario detection and time to detection | `docs/simulation-results.md`, `docs/simulation-results-tables.md`, README | `results/simulation/v1/evaluation.json` | `switchback evaluate` (commit 02b33c2, clean tree); tables by `infra/audit/simulation_report.py` |
| Phase 6 post-hoc O/E calibration (switch 1.10–1.20, dental 0.99–1.01) and chance-detection levels | `docs/simulation-results.md`, `docs/deviations.md` (D-030) | `results/simulation/v1/posthoc_diagnostics.json` | `infra/audit/simulation_posthoc_diagnostics.py` |
| Phase 6 Synthea member counts per molecule, molecule selection, name check, timing | `docs/simulation-results.md`, `docs/deviations.md` (D-027), `sim/synthea/VERSION` | `results/simulation/v1/cohort.json`, `name_check.json`, `timing.json` | `switchback simulate names|cohort|timing` |
| Phase 5 post-hoc corrected S4 (D-026): coverage, S4 and composite hit rates, Δ, Holm p, decision for variants (a) and (b) | `docs/backtest-results.md` (D-026 section, summary, robustness), README, CHANGELOG | `results/backtest/posthoc_s4_d026.json` | `infra/audit/backtest_s4_posthoc.py` (commit 54de17d, clean tree) |
| Phase 5 post-hoc S5 without the control-selection asymmetry (OAI-only; letter-eligible events) | `docs/backtest-results.md` (S5 section, summary, robustness) | `results/backtest/posthoc_s5_symmetric.json` | `infra/audit/backtest_s5_posthoc.py` (commit 5f0a25a, clean tree) |
| Phase 6 v2: family-wise false alarms per method, v1 vs v2 table, acceptance, Cox and composite detection, classification, failure regions | `docs/simulation-results.md`, `docs/simulation-results-tables-v2.md`, README, site Signal Lab | `results/simulation/v2/evaluation.json` | `SWITCHBACK_SIM_PLAN=2 switchback evaluate` (commit c47bdb1, clean tree) |
| Phase 6 v2 residual O/E calibration and chance-detection levels | `docs/simulation-results.md` | `results/simulation/v2/posthoc_diagnostics.json` | `SWITCHBACK_SIM_PLAN=2 python infra/audit/simulation_posthoc_diagnostics.py` |
| D-030 root cause (0 switches in weeks 0–3; O/E with a later baseline 0.96–1.04) | `docs/simulation-plan-v2.md`, `docs/deviations.md`, `docs/simulation-results.md` | `results/simulation/v1/d030_diagnosis.json` | `infra/audit/simulation_d030_diagnosis.py` |
| Phase 7 demo: affected members and pharmacies, time to list, outreach counts, readability; catalog check | site Recall page, README | `results/recall/demo_response.json`, `results/recall/catalog_check.json` | `switchback recall catalog`, `switchback recall demo` |
