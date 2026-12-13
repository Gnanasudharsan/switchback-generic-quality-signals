# Phase 6 simulation plan (pre-registered before any Monte Carlo run)

- **Version:** 1
- **Status:** written and committed **before** any Monte Carlo replicate was simulated. The SHA-256
  of this file is recorded in `docs/simulation-plan.sha256` and in the ledger (R-047). The Monte
  Carlo runner refuses to start if the file's hash differs. Any later change is logged in
  `docs/deviations.md` first, with the reason, and gets a new version and hash.
- **Scope:** synthetic data only. No real patient data, no real outcome data, no real manufacturer.
  Every manufacturer below is fictional. Behavioral scores exist only for these fictional firms.

## 1. Question

With the behavioral signals Switchback can compute from dispensing data (patient-driven switches
including switchbacks to the prior manufacturer, early discontinuation, add-on therapy, ER or
inpatient visits), how often, how fast, and at what false-alarm cost can a planted quality defect
of a given size be detected, and where do the methods fail (small effects, small populations,
heavy supply churn)?

## 2. Synthetic population

**Synthea** (Java; the official release jar from github.com/synthetichealth/synthea, version and
SHA-256 recorded in `sim/synthea/VERSION`) generates one base population once, with a fixed seed:

- `-p 10000 -s 20261213 --exporter.years_of_history=5 --exporter.fhir.export=false
  --exporter.csv.export=true`, default state (Massachusetts), default modules. Ten thousand people
  with five years of history keep the output well inside the 20 GB disk guard. Generation time
  and output size are recorded.
- From Synthea's `medications.csv`, a **therapy episode** is a member's order for one of the study
  molecules (Section 3), matched on the medication description. Synthea supplies demographics,
  the molecule, and the medication start and stop dates. Everything after that (fills,
  manufacturers, pharmacies, outcomes) comes from the dispensing simulator.
- If Synthea prescribes a first-choice molecule to fewer than 100 members, it is replaced before
  any replicate by the next molecule in its row of Section 3 that reaches 100, and the swap is
  logged as a deviation. If no molecule of a row reaches 100, the row is dropped and logged. The
  check uses member counts only.
- **Population sizes for the grid** (members on therapy, all molecules combined): 5,000; 20,000;
  50,000. Members are drawn from the Synthea episodes **with replacement** (new member IDs; each
  draw keeps its molecule, and its therapy start is shifted by a uniform random offset of
  0–104 weeks). Resampling repeats Synthea timelines; this is a stated limitation.

## 3. Molecules and fictional manufacturers

| Condition (Synthea) | Molecule (first choice; fallbacks in order) |
|---|---|
| Hypothyroidism | levothyroxine |
| Epilepsy / seizure disorder | lamotrigine; levetiracetam; phenytoin |
| Depression | sertraline; citalopram; fluoxetine |
| Type 2 diabetes | metformin |
| Hypertension | amlodipine; lisinopril; hydrochlorothiazide |

Each molecule has **four fictional manufacturers**. Names are invented for this project and checked,
before the first replicate, against every firm name in the project's real-firm tables (recalls,
warning letters, import alerts, inspections, NDC labelers, FAERS makers); any name with an exact
match or a fuzzy match (token-set ratio ≥ 90) is replaced and the replacement logged.

| Code | Name | Market share at start (each molecule) |
|---|---|---|
| M1 | Halden Labs | 40% |
| M2 | Mireva Pharma | 30% |
| M3 | Ostrava Generics | 20% |
| M4 | Pellwick Pharmaceuticals | 10% |

## 4. Dispensing simulator (`switchback/simulate/dispensing.py`, seeded, documented)

Time unit: week. Simulated span: **104 weeks** per replicate (weeks 0–103). Fills happen in 4-week
**cycles**.

- **Pharmacies:** one per 400 members (rounded up, minimum 5). Each member has a home pharmacy
  drawn uniformly; 5% of members move to another pharmacy per year (probability 0.05/13 per
  cycle).
- **Stock:** each pharmacy stocks exactly one manufacturer per molecule at a time, drawn at start
  from the market shares.
- **Fills:** 28-day supply, one fill per cycle; each member fills in a fixed week of the cycle
  (phase 0–3, uniform). There is no adherence delay (a stated simplification). A member is on
  therapy from the (shifted) start to the earlier of week 103, the Synthea stop, or a
  discontinuation. The member gets the manufacturer the pharmacy stocks in the fill week, unless
  the member has an active **DAW** request (below).
- **Supply events (pharmacy-driven switches)** per pharmacy-molecule, as weekly Bernoulli draws
  with rate/52:
  - *contract change* (price or wholesaler change): permanent switch to another manufacturer
    drawn by market share;
  - *stockout*: temporary switch to another manufacturer for 2–8 weeks (uniform), then back.
  Rates by **supply-churn level**: low 0.5, medium 1.5, high 4 events per pharmacy-molecule-year,
  split 60% contract change, 40% stockout.
- **DAW codes:** 2% of fills carry DAW 1 (prescriber) at random. After a patient-driven switch
  request, the member's later fills carry DAW 2 (patient request) for the requested manufacturer
  with probability 0.6 (decided at the request); otherwise the pharmacy fills from stock.
- **Outcomes per member-cycle on therapy** (baseline probabilities per 4-week cycle):
  - adverse experience (latent, not observed): 2%;
  - given an adverse experience: a **patient-driven switch** request 35% (to the member's
    previous manufacturer if it differs from the current one, which is a switchback; otherwise to
    another manufacturer drawn by share), early discontinuation 15%, add-on therapy start 10%,
    ER or inpatient visit 5% (independent draws; a discontinued member leaves therapy);
  - background (not caused by the product): ER visit 1%, discontinuation 1%, add-on start 0.5%,
    patient-driven switch 0.5% per cycle;
  - **negative-control outcomes** (never affected by a defect or a switch): accidental-injury ER
    visit 0.3% and dental visit 4% per cycle.
- **Confounders built in:**
  - *Switch (nocebo) effect:* any manufacturer change, including a pharmacy-driven one,
    multiplies the adverse-experience probability by 1.3 in the first cycle after the change
    (pill-appearance effect), for every manufacturer.
  - *Seasonality:* background ER visits ×1.25 in weeks 0–12 and 52–64 (winter).
  - *Share drift:* in medium and high churn, contract changes go to M4 (the cheapest) with
    probability 0.4 instead of by share.
- **Planted defect:** in a defect scenario, one (molecule, manufacturer) cell is defective from
  week 40 to week 65 (26 weeks). During the defect, each member-cycle on that product has its
  adverse-experience probability multiplied by the **effect size RR**. The defective cell is drawn
  per replicate from the 20 cells with probability proportional to starting share. The ground
  truth (cell, start, end, RR, or "no defect") is written for every replicate.

## 5. Signal methods (`switchback/simulate/signals.py`)

Each method produces **alarms**: (molecule, manufacturer, alarm week). Monitoring runs from week 26
(weeks 0–25 are the baseline) to week 103. All looks use only data up to the look week.

- **(a) Switch classification.** A switch is **pharmacy-driven** if at least 3 members of the same
  pharmacy, or at least 30% of its members on the molecule, change to the same manufacturer in the
  same week; otherwise a switch is **patient-driven** if the member returns to the immediately
  prior manufacturer within 12 weeks of the previous switch, or the fill carries DAW 2. Other
  switches are **unclassified**. Accuracy against the simulator's true labels is reported.
- **(b) Self-controlled comparison (primary).** For members whose switch onto manufacturer *m* was
  classified pharmacy-driven (quasi-random exposure), count each outcome (patient-driven switch,
  discontinuation, add-on start, ER visit) in the 12 weeks after and the 12 weeks before the
  switch. The after/before split for *m* is compared with the pooled split for pharmacy-driven
  switches onto the other manufacturers of the molecule (ratio of ratios, which removes the
  nocebo effect) by a one-sided exact conditional binomial test. Looks every 4 weeks from week 26,
  on switches whose 12-week after-window has ended. Alarm when the BH-adjusted p < 0.05.
- **(c) Survival.** Cox model (lifelines) per molecule of time from the start of a manufacturer
  spell to a patient-driven switch or discontinuation, with indicator covariates for the
  manufacturers and the way the spell began (pharmacy-driven, patient-driven, first fill) as a
  stratum, fitted at weeks 52, 66, 80 and 92 on data to date. Alarm when a manufacturer's hazard
  ratio versus the others has a lower 95% bound > 1 after BH. Because Cox fits are slow, method
  (c) runs on the **first 20 replicates of every scenario** only, and its metrics carry that
  smaller number.
- **(d) Sequential monitoring.** Per cell and week: observed patient-driven switches vs expected
  (the cell's member-weeks × the molecule's other manufacturers' rate in weeks 0–25). Poisson
  CUSUM (k from λ₁ = 2λ₀; h for an in-control ARL of 104 weeks from `signals/cusum.py`,
  precomputed once on a log grid of 41 λ₀ values from 0.01 to 100 and taken at the grid value
  nearest λ₀) and MaxSPRT (α = 0.05, surveillance length = the cell's expected count over weeks
  26–103; `signals/maxsprt.py`). Alarm at the first signal of either.
- **(e) Empirical Bayes shrinkage.** Gamma–Poisson shrinkage of each cell's observed/expected
  patient-driven switches (expected as in (d), cumulated from week 26) across the 20 cells, prior
  fitted by the method of moments at each 4-week look; alarm when the posterior 5th percentile of
  the rate ratio is > 1.
- **(f) Negative controls and FDR.** Benjamini–Hochberg at q = 0.05 across the 20 cells × 4
  outcomes at each look for (b), and across the 20 cells at each look for (c). Methods (b), (d)
  and (e) are also run on the two negative-control outcomes; alarms there are false by
  construction and are reported as a calibration check.

**Composite score for review** (what a reviewer would see): a cell is flagged when (b) alarms, or
when (d) and (e) both alarm within 8 weeks of each other. (c) is left out of the composite because
it runs on 20 replicates per scenario only. The score is computed for fictional firms only and is
labeled "signal for review, not evidence of a quality defect".

## 6. Scenarios, replicates and seeds

| Factor | Levels |
|---|---|
| Effect size RR | 1 (no defect), 1.25, 1.5, 2, 3 |
| Population (members on therapy) | 5,000; 20,000; 50,000 |
| Supply churn | low, medium, high |

45 scenarios. **Replicates:** 100 for each RR = 1 (no-defect) scenario and 50 for each defect
scenario: 2,700 replicates in all (900 no-defect, 1,800 defect). The Monte Carlo standard error of
a detection rate is at most 7.1 percentage points (50 replicates) and of a false-alarm proportion
at most 5 points (100 replicates). If the full grid would take more than 6 hours of machine time
(measured on the first 5 replicates of the largest scenario, timing only, no metric looked at),
replicates are halved for the 50,000 level only, and the change is logged before continuing.

**Seeds:** master seed `20261213`. Replicate *r* of scenario *s* uses
`numpy.random.default_rng([20261213, s, r])`; Synthea uses `-s 20261213`. The scenario index *s*
follows the table order (RR fastest, then population, then churn), starting at 0.

## 7. Metrics (exact definitions)

For each method and scenario:

1. **Detection rate:** share of defect replicates with an alarm for the defective cell between
   defect start (week 40) and 26 weeks after defect end (week 91). Wilson 95% CI.
2. **Time to detection:** weeks from defect start to the first such alarm, among detecting
   replicates. Median and interquartile range, with a bootstrap 95% CI for the median
   (2,000 resamples, seed 20261213).
3. **False alarms per year:** alarms on non-defective cells, divided by the monitored cell-years
   (20 cells × 78 monitored weeks / 52 per replicate; 19 cells in defect scenarios), reported
   separately for defect and no-defect scenarios. Also the share of no-defect replicates with any
   alarm (family-wise false-alarm proportion), Wilson 95% CI.
4. **Wrong-cell alarms:** in defect scenarios, alarms on another manufacturer of the defective
   molecule between weeks 40 and 91 (stockout and patient switches move members between cells).
5. **Power curves:** detection rate against RR, one curve per population size, one panel per
   churn level, per method.
6. **Negative-control alarm rate** per method: alarms on the negative-control outcomes per
   cell-year.
7. **Switch classification accuracy:** sensitivity and specificity of method (a) against the true
   labels, pooled over replicates per churn level.

**Failure reporting:** every scenario where a method's detection rate < 50%, or false alarms per
year > 1, or median time to detection > 26 weeks, is listed as a failure region.

**Ground-truth recovery** (acceptance): in RR ≥ 2 scenarios with 20,000 or more members and low
churn, the composite flags the planted cell in at least 80% of replicates. No target is set for the
other scenarios; they are reported as they come out.

## 8. Compute limits and outputs

- Monte Carlo runs locally in Python (numpy, lifelines). BigQuery receives only the summary tables
  (batch loads, `CREATE OR REPLACE`), so replicates never touch the sandbox.
- Synthea runs once (10,000 people). Its output stays under `data/` (git-ignored); only the cohort
  summary (members per molecule) is committed.
- Each replicate writes its ground truth and its alarms per method to
  `data/staged/simulation/replicates/`; progress goes to a file on disk, and a completion marker is
  written at the end. The evaluation refuses incomplete runs and writes
  `results/simulation/evaluation.json` and the power-curve charts.

## 9. Limitations stated in advance

- The simulator encodes assumptions (outcome probabilities, churn, nocebo effect) chosen from
  general knowledge, not fitted to real dispensing data. Results show how the methods behave under
  these assumptions, not real-world performance.
- Synthea medication patterns are simplified; resampling to reach 20,000 and 50,000 members repeats
  Synthea timelines; there is no adherence delay.
- Everything here concerns fictional manufacturers. Nothing in Phase 6 says anything about a real
  manufacturer.
