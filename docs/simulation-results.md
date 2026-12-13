# Phase 6 simulation results (Monte Carlo evaluation, plan v2 with the v1 comparison)

**Synthetic data and fictional manufacturers only** (Halden Labs, Mireva Pharma, Ostrava Generics,
Pellwick Labs). No real patient, no real outcome and no real manufacturer is involved. Every alarm
is a *signal for review*, not evidence of a quality defect.

**Final (owner decision R-049, tag `phase-6`):** there is no plan v3. The plan v2 result is the
Phase 6 finding: **only the Cox comparison against concurrent manufacturers passes the
pre-specified 20% family-wise false-alarm rule; the composite and the other methods fail it, and
the composite acceptance check is not met.** The v1 results are kept below, unchanged, for
comparison.

- **Plan v2:** `docs/simulation-plan-v2.md`, SHA-256 `7039c796…1917c302f`, committed before any v2
  code change or replicate (D-032). Implementation bug found before any v2 replicate: D-033.
- **Results files:** `results/simulation/v2/evaluation.json` (clean tree, commit c47bdb1),
  `results/simulation/v2/posthoc_diagnostics.json` (post-hoc calibration and chance levels),
  generated tables `docs/simulation-results-tables-v2.md`. v1 files are in `results/simulation/v1/`.
- **Grid:** 45 scenarios × 100 replicates = 4,500 (900 no-defect); Cox on all 4,500. Wilson 95% CIs.

## Why v2

The v1 simulator started every member cold at week 0, so no switch could happen in weeks 0–3 and
the weeks 0–25 baseline was too low: **a simulator bug** (D-030 diagnosis,
`results/simulation/v1/d030_diagnosis.json`). Plan v2 adds a 52-week unobserved warm-up, a
family-wise false-alarm failure rule (> 20% of no-defect replicates with any alarm) and 100
replicates with Cox in every scenario.

## Summary (v2)

**Only the Cox comparison against concurrent manufacturers passes the family-wise rule.** It
alarmed in 104 of 900 no-defect replicates (**11.6%, 9.6–13.8**) and detected an RR 2 defect in
47–88% of replicates at 20,000 or more members (e.g. 47%, 38–57, at 20,000 members and low churn;
82%, 73–88, at 50,000) and an RR 3 defect in 90–100%. Its median time to detection is 26 weeks at
RR 2 (its looks are at weeks 52, 66, 80 and 92).

**The composite fails the family-wise rule and the acceptance check.** It alarmed in 74.1%
(71.2–76.9) of no-defect replicates, and at RR ≥ 2, ≥ 20,000 members and low churn it flagged the
planted cell in 57%, 96%, 78% and 99% of replicates (target 80% in all four): **acceptance not
met**. With the start-up bug fixed, part of the v1 "detection" disappears: in v1 the same check
read 96–100%, mostly because the composite alarmed almost everywhere.

| Method | v1: no-defect replicates with any alarm | v2: same (Wilson 95% CI) | v2: fails 20% rule |
|---|---|---|---|
| (b) Self-controlled ratio of ratios | 483/900 (53.7%) | 499/900 (55.4%; 52.2–58.7) | yes |
| (c) Cox vs concurrent manufacturers | 21/180 (11.7%) | 104/900 (11.6%; 9.6–13.8) | **no** |
| (d) CUSUM / MaxSPRT vs baseline | 900/900 (100%) | 892/900 (99.1%; 98.3–99.5) | yes |
| (e) Empirical Bayes | 884/900 (98.2%) | 432/900 (48.0%; 44.8–51.3) | yes |
| Composite | 891/900 (99.0%) | 667/900 (74.1%; 71.2–76.9) | yes |

| Detection of the planted cell (low churn) | v1 composite | v2 composite | v1 Cox (20 reps) | v2 Cox (100 reps) |
|---|---|---|---|---|
| RR 2, 20,000 members | 96% | 57% (47–66) | 60% | 47% (38–57) |
| RR 2, 50,000 members | 100% | 78% (69–85) | 90% | 82% (73–88) |
| RR 3, 20,000 members | 98% | 96% (90–98) | 90% | 90% (83–94) |
| RR 2, 5,000 members | 78% | 32% (24–42) | 10% | 12% (7–20) |

Other v2 results:

- **(d) still alarms almost everywhere**, as plan v2 predicted before the run: it is calibrated per
  cell (ARL 104 weeks, MaxSPRT α 0.05) and monitors 8 cells for 78 weeks, so the drift was not
  the main cause for (d). False-alarm cells per cell-year fell from 0.53 to 0.31.
- **(e) improved most** (98.2% → 48.0%) once the baseline was no longer depressed, but still fails.
- **(b) is unchanged**: low power (4–5% at RR 2 with ≥ 20,000 members, low churn) and 55%
  family-wise false alarms.
- **Chance level:** a cell drawn like the defective cell has an alarm by chance in 0.9–2.0% of
  no-defect replicates for Cox, 4.4–19.7% for the composite and 20–53% for (d)
  (`posthoc_diagnostics.json`).
- **Switch classification** (method a): sensitivity 94.9 / 90.1 / 83.3% (low / medium / high
  churn), specificity 99.5–99.6%.
- **Failure regions:** 145 scenario-method pairs (b 45, c 26, d 16, e 29, composite 29), now
  including the family-wise rule.
- **Residual calibration (plan v2 section 5):** monitoring-period O/E of patient-driven switches
  is 0.93–1.01 (v1: 1.10–1.20); the dental control is 1.00–1.02. Three no-defect scenarios fall
  below 0.95 (5,000 low 0.93; 20,000 low 0.94; 20,000 medium 0.95), reported as **residual
  drift**, now slightly downward.

## What v2 means for Switchback

- A behavioral score built on **concurrent comparison** (Cox against the other manufacturers of
  the same molecule in the same weeks) is the only one of the pre-specified methods that keeps
  false alarms near 10% while detecting large defects (RR ≥ 2–3) in populations of 20,000+.
- **Fixed-baseline sequential methods need family-wise calibration** before they can be used;
  per-cell ARL or α settings alarm somewhere in nearly every year of monitoring.
- Small populations (5,000 members) and RR ≤ 1.5 remain out of reach for every method.
- All of this is under the simulator's assumptions (synthetic members, fictional manufacturers);
  it says nothing about real manufacturers.

## v1 vs v2: does any conclusion change?

| v1 conclusion | v2 |
|---|---|
| Acceptance met on its metric, but not a detection claim | **Changed:** acceptance not met (57–99%) |
| Only Cox detects and stays quiet | **Unchanged**, now with ±10-point intervals |
| (d) and (e) fail on false alarms | **Unchanged** (both above 20%); (e) much improved |
| (b) has low power | **Unchanged** |

## Plan v1 results (archived, unchanged)

**Synthetic data and fictional manufacturers only** (Halden Labs, Mireva Pharma, Ostrava Generics,
Pellwick Labs). No real patient, no real outcome and no real manufacturer is involved. Every alarm
below is a *signal for review*, not evidence of a quality defect.

- **Plan:** `docs/simulation-plan.md` v1, SHA-256 `ec798acb…e9908dc0`, committed before any replicate
  (R-047.C1). Changes made before any replicate: D-027. Evaluation definitions: D-028 (before any
  metric). Provenance bug: D-029. Finding after results: D-030 (not fixed, blocked).
- **Results files:**
  - `results/simulation/v1/evaluation.json`: pre-specified metrics, clean tree, commit 02b33c2.
  - `results/simulation/v1/posthoc_diagnostics.json`: post hoc, D-030.
  - `results/simulation/v1/power_curves_*.svg`.
  - `results/simulation/v1/name_check.json`, `cohort.json` and `timing.json`.
- **Full tables:** `docs/simulation-results-tables.md` (generated by
  `infra/audit/simulation_report.py`).
- **Run:** 2,700 replicates (45 scenarios: 100 per no-defect scenario, 50 per defect scenario).
  Method (c) Cox ran on the first 20 replicates of every scenario. The grid ran 02:34–02:38 UTC
  on 4 worker processes (completion marker); the timing check was well under the plan's 6-hour rule, so nothing was halved.

### Summary

1. **The pre-specified acceptance check is met, but the result does not mean what it was meant to
   mean.** The composite flagged the planted cell in 96% (RR 2, 20,000 members, low churn), 98%
   (RR 3, 20,000), 100% (RR 2, 50,000) and 100% (RR 3, 50,000) of replicates (target 80%). In the
   same no-defect scenarios, the composite has an alarm somewhere in **99% of replicates (891/900,
   Wilson 95% CI 98.1–99.5%)**. A cell drawn the way the defect is drawn gets an alarm in the
   detection window anyway in 59–79% of no-defect replicates at those sizes (post hoc, D-030). Most
   of the composite's "detection" is therefore alarms that would have fired without a defect.
2. **Methods (d) sequential (CUSUM + MaxSPRT) and (e) empirical Bayes fail on false alarms.**
   Family-wise false alarms on no-defect replicates: (d) 900/900 (100%, 99.6–100%), (e) 884/900
   (98.2%, 97.1–98.9%). False-alarm cells per cell-year average 0.53 for (d) and 0.61 for (e).
   They also alarm on the negative-control outcomes: (d) 0.24–0.46 and (e) 0.20–0.28 alarming
   cells per cell-year across the no-defect scenarios. For (d) this is roughly what the plan's
   in-control ARL of 104 weeks per cell implies over 78 monitored weeks, even on a well-calibrated
   series. Part of (d)'s false-alarm rate is therefore built into the plan's design, before any
   drift.
3. **Why (D-030, post hoc):** in no-defect replicates the simulator's patient-switch rate in the
   monitoring period runs 10–20% above the weeks 0–25 baseline in every scenario (observed/expected
   1.10–1.20). The stationary dental negative control stays at 0.99–1.01. Methods (d) and (e)
   compare each cell with a fixed baseline-period rate, so a population-wide drift reads as an
   excess in every cell. Part of this is a simulator artifact (no burn-in: every member starts at
   week 0 and switch-related processes build up over time). Part is a real weakness of
   fixed-baseline monitoring: real dispensing data drift too.
4. **Method (c) Cox, which compares each manufacturer with the others concurrently, is the only
   method that both detects and stays quiet.** No-defect family-wise false alarms: 21/180 (11.7%,
   7.8–17.2%), 0.01 alarming cells per cell-year. Detection at RR 2 with 20,000–50,000 members:
   45–95% depending on churn. At RR 3: 90–100%. The chance level is 0–3%. Its median time to
   detection is 26 weeks, or 12 weeks at RR 3 with 50,000 members. It is set by the plan's four
   fixed looks (weeks 52, 66, 80, 92; the first look is 12 weeks after defect onset). It ran on 20 replicates per scenario only, so its
   intervals are wide.
5. **Method (b) self-controlled comparison (the plan's "primary") has little power.** Detection is
   at most 34% in every scenario except RR 3 with 50,000 members and high churn (66%). Its no-defect
   family-wise rate is still 53.7% (50.4–56.9%), because it tests 8 cells × 4 outcomes at 20 looks
   with BH within each look only.
6. **Switch classification (a) works as designed.** Patient-driven switches are recognised with
   sensitivity 95.4% (low churn), 90.6% (medium) and 83.2% (high), and specificity 99.5–99.6%
   (pooled over replicates; the counts are in the results file).

### What this means for Switchback

- Signals that compare a manufacturer with **concurrent** comparators on the same molecule are
  the ones worth carrying forward (Cox here; the ratio-of-ratios idea in (b) is right, but it
  needs more exposure than pharmacy-driven switches provide).
- Fixed-baseline surveillance of a single drifting series (CUSUM, MaxSPRT, Gamma-Poisson shrinkage
  against a baseline period) is not usable as specified: it would flag every manufacturer.
- None of these numbers says anything about real manufacturers or real products. They describe
  the methods on a simulator whose parameters are assumptions (plan Section 4).

### Failure regions (pre-specified rule, plan 7)

The rule lists a scenario when detection < 50%, false alarms > 1 per cell-year, or median time to
detection > 26 weeks. It lists **60 method-scenario pairs**, all from (b) (35) and (c) (25):

- 60 for detection < 50%;
- 13 also for median time to detection > 26 weeks.

**The rule does not catch the main failure.** (d), (e) and the composite never exceed 1 false-alarm
cell per cell-year (0.32–0.67 across all scenarios), yet nearly every no-defect replicate
alarms. The plan's
failure rule uses a per-cell-year threshold and no family-wise or chance-level criterion. This is
reported as a limitation of the plan, not patched.

Where each method fails, in words:

| Method | Fails where | Works where |
|---|---|---|
| (b) self-controlled | almost everywhere (low detection) | nowhere reliably; best at RR 3 with 50,000 members and high churn (66%) |
| (c) Cox | 5,000 members, and RR ≤ 1.5 at any size | RR ≥ 2 with ≥ 20,000 members (45–95%), RR 3 with ≥ 20,000 (90–100%), with a low false-alarm rate |
| (d) sequential | specificity everywhere (100% family-wise) | its detection rates are inflated by chance alarms and are not interpretable alone |
| (e) empirical Bayes | specificity everywhere (98% family-wise; nearly every cell at ≥ 20,000) | as (d) |
| composite | specificity, inherited from (d) and (e) | as (d) |

### Robustness of the headline claims

| Claim | Status |
|---|---|
| Ground truth recovered by the composite at RR ≥ 2, ≥ 20,000 members, low churn (acceptance) | **met on the pre-specified metric but not supported as a detection claim**: the chance level is 59–79% |
| (d), (e) and the composite have unacceptable false-alarm rates in this simulator | **robust**: 98–100% family-wise in all 9 no-defect scenarios |
| Cox detects RR ≥ 2 at ≥ 20,000 members with few false alarms | **supported, fragile**: 20 replicates per scenario, wide intervals |
| (b) has low power | **robust** across all 36 defect scenarios |
| Switch classification separates pharmacy- from patient-driven switches | **robust** in this simulator (it uses the same rules that generate pharmacy events, so it is optimistic) |
| The fixed-baseline failure is caused by drift | **supported post hoc** (D-030); not a pre-specified analysis |

### Limitations

- **Simulator assumptions drive everything.** Outcome probabilities, nocebo, churn rates and
  pharmacy behaviour are assumptions (plan Section 4), not estimates from real data.
- **No burn-in (D-030).** The upward drift in switching is at least partly an artifact.
  A plan v2 with a burn-in, or with concurrent expected counts for (d) and (e), would need owner
  approval, a new hash and a full re-run.
- **Two molecules, 8 cells (D-027).** Synthea's 10,000 people gave too few members for the
  hypothyroidism, epilepsy and depression rows.
- **Resampled population.** Members are drawn with replacement from the therapy episodes of 1,815
  Synthea members (metformin 455, amlodipine 1,360; `cohort.json`), so timelines repeat.
- **Cox on 20 replicates per scenario.** Its intervals are wide.
- **Classification is optimistic.** The simulator's pharmacy events follow the same pattern
  (many members switching together) that method (a) looks for.

### Numbers trace

Every number above is in `results/simulation/v1/evaluation.json` (no-defect summary, scenario
metrics, acceptance, classification, failure regions) or
`results/simulation/v1/posthoc_diagnostics.json` (calibration and chance levels), and every scenario
number is in `docs/simulation-results-tables.md`. Rows are added to `docs/numbers-trace.md`.
