# Phase 6 simulation plan, version 2 (pre-registered before any v2 replicate)

- **Version:** 2. Supersedes version 1 (`docs/simulation-plan.md`, SHA-256 `ec798acb…e9908dc0`)
  for new runs only. Version 1, its frozen hash and its results stay unchanged and are reported
  next to version 2.
- **Status:** written and committed **before** any v2 Monte Carlo replicate was simulated and
  before any v2 code change. The SHA-256 of this file is recorded in
  `docs/simulation-plan-v2.sha256` and in the ledger (R-048). The runner refuses to start a v2 run
  if the file's hash differs. Any later change is logged in `docs/deviations.md` first and gets a
  new version and hash.
- **Why a version 2:** the v1 evaluation found near-100% family-wise false alarms for methods (d)
  and (e) (D-030). The diagnosis (`results/simulation/d030_diagnosis.json`,
  `infra/audit/simulation_d030_diagnosis.py`) found a **simulator bug**, not intended behavior:
  every member starts the simulation with no current manufacturer and no switch history, so no
  switch can happen in the first 4-week fill cycle (0 switches in weeks 0–3 in every no-defect
  scenario), and in high churn the rate is still lower in weeks 4–11 while switch histories
  build up. The v1 baseline (weeks 0–25) therefore contains a start-up transient.
  With the baseline moved past the transient (weeks 26–51), the monitoring-period
  observed/expected ratio of patient-driven switches is 0.96–1.04 (v1 baseline: 1.10–1.20); the
  dental negative control is 0.99–1.01 either way. A real dispensing population is observed
  mid-stream, with history; the simulator should be too.
- **Scope:** synthetic data only. No real patient data, no real outcome data, no real manufacturer.
  Every manufacturer is fictional. Behavioral scores exist only for these fictional firms.

Everything in version 1 applies unchanged except the items in Sections 1 to 5 below.

## 1. Simulator fix: warm-up (burn-in) period

The simulator runs **52 warm-up weeks** (weeks −52 to −1) before week 0. Observation, the
baseline (weeks 0–25), monitoring (weeks 26–103), the defect (weeks 40–65) and every metric keep
their v1 weeks.

During the warm-up:

- supply events (contract changes, stockouts, share drift) run exactly as in v1;
- members already on therapy at week 0 (Synthea start on or before the window start, i.e.
  cohort start week 0) fill every cycle from week −52 at their home pharmacy, with DAW 1 and
  DAW 2 as in v1, so their current manufacturer, previous manufacturer and pending DAW 2 request
  at week 0 come from a history;
- adverse experiences (with the nocebo effect) and the latent patient-driven switch requests they
  cause are simulated, because they drive later switches and switchbacks;
- **nothing is observed:** no fill, switch or outcome event dated before week 0 is written, and no
  member leaves therapy during the warm-up (discontinuation, add-on, ER and negative-control draws
  are not made), so the cohort observed from week 0 is the same set of members as the plan 2
  draw;
- members whose therapy starts after week 0 begin at their start week, as in v1 (a true first
  fill).

The defect cannot occur in the warm-up (it is dated weeks 40–65). The fix changes no method,
threshold, window or metric.

**Not added:** a concurrent other-manufacturer comparator for (d) and (e). The owner's
instruction (R-048.C2) asks for it only if the drift is intended behavior; it is a bug, so the bug
is fixed and methods (d) and (e) stay as pre-specified in v1, which also keeps v1 and v2
comparable method by method.

## 2. New failure rule: family-wise false alarms

In addition to the v1 failure rules (Section 7 of v1), **any method that alarms in more than 20%
of no-defect replicates fails** (family-wise false-alarm proportion: share of no-defect
replicates with at least one alarm on any cell in weeks 26–103). It is reported **per method**:

- per no-defect scenario (9 scenarios), with the Wilson 95% CI; a scenario is listed as a failure
  region when the point estimate exceeds 20%;
- pooled over the 9 no-defect scenarios; the method **fails the family-wise rule** when the pooled
  point estimate exceeds 20%.

Methods: (b), (c), (d), (e) and the composite. A method that fails the rule has no usable
detection claim, whatever its detection rate: the evaluation reports its detection rate next to
the chance-detection level (probability that a no-defect replicate has an alarm on a cell drawn as
the defective cell is drawn).

**Prediction stated in advance** (so it cannot be read as a finding chosen after the fact):
(d) is calibrated per cell (CUSUM in-control ARL 104 weeks, MaxSPRT α 0.05 per cell) and
monitored over 78 weeks in 8 cells, so it is expected to exceed 20% family-wise even without any
drift. (e) alarms at any of 20 looks on any of 8 cells and is expected to exceed 20% as well.
Version 2 does not recalibrate them: that would be a method change, to be decided by the owner.

## 3. Replicates: enough Cox replicates for intervals of about ±10 points

- **Replicates:** 100 for **every** scenario (no-defect and defect): 4,500 replicates in all
  (900 no-defect, 3,600 defect).
- **Method (c), Cox,** runs on **all** 100 replicates of every scenario (v1: the first 20). The
  Wilson 95% CI half-width with 100 replicates is at most 9.6 percentage points (at 50%), so every
  detection rate and family-wise false-alarm proportion, including Cox's, has an interval no wider
  than about ±10 points.
- **Seeds:** unchanged scheme. Replicate *r* of scenario *s* uses
  `numpy.random.default_rng([20261213, s, r])`; scenario indices as in v1. Because the warm-up
  draws random numbers, a v2 replicate is not the same draw as the v1 replicate with the same
  seed.
- **Timing rule:** as v1 (total single-process seconds over the grid, U-23), measured on the first
  5 replicates of the largest scenario with timings only; if the grid would exceed 6 hours,
  replicates are halved for the 50,000 level only and the change is logged before continuing. The
  grid runs in parallel worker processes; nothing else heavy runs alongside it.

## 4. Archive of version 1 and outputs

- v1 results move to `results/simulation/v1/` unchanged (byte-identical files, moved with
  `git mv`); v1 replicates stay in `data/staged/simulation/replicates/`.
- v2 replicates go to `data/staged/simulation/v2/replicates/`, with their own progress file and
  completion marker; the v2 evaluation writes `results/simulation/v2/evaluation.json` and its
  power curves.
- `docs/simulation-results.md` reports v2 with a v1 comparison table (each method's family-wise
  false-alarm proportion, detection at the acceptance scenarios, Cox detection with its interval,
  failure-region counts) and the v1 numbers unchanged.

## 5. Acceptance and reporting

The v1 ground-truth recovery check (composite flags the planted cell in ≥ 80% of replicates at
RR ≥ 2, ≥ 20,000 members, low churn) is reported as in v1, **together with** the composite's
family-wise false-alarm proportion and the chance-detection level. If the composite fails the
family-wise rule, the acceptance check is reported as "met on its metric, not a detection claim".
A post-hoc O/E calibration check (as in `infra/audit/simulation_posthoc_diagnostics.py`) is run on
the v2 simulator; if the monitoring-period O/E of patient-driven switches is outside 0.95–1.05 in
any no-defect scenario, that is reported as residual drift.

## 6. Limitations (in addition to version 1)

- The warm-up length (52 weeks) is a choice, not fitted. In the v1 diagnosis the patient-driven
  switch rate is 0 in weeks 0–3 in every scenario and, in high churn, still about 10% below its
  later level in weeks 4–11; 52 weeks is several times that transient.
- Version 2 is designed after the v1 results were read. It fixes a diagnosed bug and adds a
  stricter failure rule; it does not tune any method to the v1 results.
