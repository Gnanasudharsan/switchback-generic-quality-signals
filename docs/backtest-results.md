# Historical backtest results (Phase 5)

> **Signals are for review, not evidence of a quality defect.** FAERS reports do not establish
> causation, and counts are not incidence. Real manufacturers appear here only through public FDA
> records (recalls, warning letters, import alerts, inspection classifications), each linked to its
> source in the [event index](backtest-event-index.md). No behavioral score is attached to any
> real manufacturer.

## Summary

**No detectable early signal.** Across 684 real Class I and II recalls of multisource oral solid
generics (2014–2024), the pre-registered composite of five public signals fired in the 52 weeks
before the recall for 14.3% of recalled products (98 of 684; Wilson 95% CI 11.9–17.2%) and for
15.3% of matched comparison products from firms without a recall (303 of 1,975; 13.8–17.0%).
The excess hit rate Δ is −1.0 percentage points (firm-cluster bootstrap 95% CI −7.4 to 6.0;
matched-set permutation p = 0.53). Under the pre-registered decision rule this is **"no
detectable early signal"**. The study could detect a Δ of about 4.7 points with 80% power
(minimum detectable Δ), so a smaller real advantage may have been missed.

The null result holds in **every** sensitivity analysis: the decision is "no detectable early
signal" in all 26 analyses that have controls, and every composite Δ lies between −2.2 and +2.1
points with a CI that includes 0. The sign of Δ is not stable (it turns positive in 5 analyses),
which is what a true difference near zero looks like.

Two findings need care:

- **S5 (regulatory actions) is the only signal that passes the Holm correction**
  (events 9.2% vs controls 4.1%, Holm p < 0.001). This is mostly **built into the design**: the
  protocol excludes controls whose firm had a warning letter or import alert in the window, so a
  control can fire S5 only through an OAI inspection. Without inspections, 0 of 1,975 controls
  can fire. S5 therefore does not show that regulatory actions anticipate recalls more often than
  chance. **Part of S5's advantage is structural:** 19 of 588 events and 0 of 1,975 controls had a
  warning letter or import alert in the window, because of how controls were selected. A
  **post-hoc** comparison that removes this asymmetry (events restricted to firms that could have
  been controls) gives S5 4.3% vs 4.6%, Δ −0.2 points (−3.2 to 3.5), p = 0.73. S5 is **not** a
  validated signal; see [S5](#s5-why-informative-does-not-mean-early-warning).
- **A gap in S4 found after the results (D-026, a bug).** The registered S4 can fire only for
  301 of 684 events, because 380 events have no Medicaid share series under their firm id and are
  counted as "no signal". The registered S4 stays the primary result. A clearly labelled
  **post-hoc corrected S4**, which identifies the recalled product by its NDCs' labeler codes,
  does **not** change the composite decision (Δ +1.8 points, −4.1 to 8.6, p = 0.30: still "no
  detectable early signal"). It does make S4 Holm-informative post hoc (11.1% vs 6.0%), which is
  a hypothesis for a pre-specified test, not a finding. See
  [D-026](#s4-gap-found-after-the-results-d-026).

FAERS-based signals (S1–S3, S3b) could be assessed for only **16 events** and 156 controls,
because manufacturer attribution in FAERS is weak for generics (protocol Section 10). They are
reported descriptively; no conclusion about them is drawn.

## What was run

- **Protocol:** `protocol-v1` (2026-12-08) with deviations D-006 to D-025, all logged before any
  outcome result existed; D-026 was found after the results.
- **Code:** tag `analysis-v1.1` (commit `0d9ddb1`), run **once** on 2026-12-13 from 01:16 to 02:09
  UTC, exit 0, completion marker written. The earlier tag `analysis-v1` was stopped without
  producing any result because its S3b critical-value computation would have needed about 3,000
  hours (D-024); `analysis-v1.1` fixes only that (identical numbers to 12 decimals) and adds SA13
  and SA14 (D-025).
- **Data:** snapshot of 2026-12-09 (sources and versions in each results file's provenance).
- **Seeds:** control selection, bootstrap, permutation, sham dates and CUSUM simulation all use
  `20261208`; 10,000 bootstrap resamples and 10,000 permutations.
- **Results files:** `results/backtest/primary.json`, `sensitivity.json`, `units_primary.json`,
  `timelines/` (one chart per event), `COMPLETE`. Each records the commit, a clean tree, the tag,
  the snapshot date and the seeds. Generated tables: [backtest-results-tables.md](backtest-results-tables.md).

### Selection

12,649 Class I/II drug recall records fell in the index period. Steps 2–6 kept 1,235 records in the
recovered set (generic status and dosage form recovered for NDCs no longer listed, D-017) and 582
in the current-directory set. Grouping into events gave **684 events (primary)** and **377
events (sensitivity)**. Each event has up to 3 controls: 1,975 controls in the primary analysis.
Full step counts are in the generated tables.

## Primary results

Composite and per-signal results, primary analysis (generated table, abbreviated):

| Signal | Events hit | Controls hit | Δ, points (95% CI) | Holm p | Not assessable (events / controls) |
|---|---|---|---|---|---|
| S1 ARIMA anomaly | 12/16 (75.0%) | 117/156 (75.0%) | 0.0 (−20.3 to 19.9) | 1.000 | 668 / 1,819 |
| S2 shrinkage IC | 0/16 (0.0%) | 4/156 (2.6%) | −2.6 (−5.5 to −0.6) | 1.000 | 668 / 1,819 |
| S3 Poisson CUSUM | 6/16 (37.5%) | 81/156 (51.9%) | −14.4 (−38.4 to 10.4) | 1.000 | 668 / 1,819 |
| S3b MaxSPRT (secondary) | 1/16 (6.2%) | 39/156 (25.0%) | −18.8 (−31.0 to −6.5) | — | 668 / 1,819 |
| S4 Medicaid share drop | 40/677 (5.9%) | 117/1,962 (6.0%) | −0.1 (−3.0 to 3.0) | 1.000 | 7 / 13 |
| S5 regulatory action | 54/588 (9.2%) | 80/1,975 (4.1%) | 5.1 (−1.6 to 13.6) | < 0.001 | 96 / 0 |
| **Composite (Any)** | **98/684 (14.3%)** | **303/1,975 (15.3%)** | **−1.0 (−7.4 to 6.0)** | — | 0 / 0 |

- **Hit rate (H_E):** 14.3% (11.9–17.2). **False-alarm proportion on controls (H_C):** 15.3%
  (13.8–17.0), i.e. 15.3% of controls alarm at least once in W. Secondary metrics: 0.57 alarms
  per control in W (1,125 alarms on 1,975 controls); 0.154 alarmed controls per product-year.
- **Primary estimand:** Δ = −1.0 points (−7.4 to 6.0), permutation p = 0.53. **Decision: no
  detectable early signal.** Minimum detectable Δ 4.7 points.
- **Lead time** among the 98 events that hit: median **26.1 weeks** by data date (bootstrap 95%
  CI 18.6–35.6) and **17.0 weeks** after adjusting for publication lags (13.4–20.1). Because
  controls fire as often as events, these lead times describe when the rules fired, not an early
  warning. **The 17.0-week figure is conditional on the 98 events that hit** (14% of events); it
  says nothing about the 586 that did not, and it is **not evidence of general early warning**.
- **Multiplicity:** Holm over S1–S5. Only S5 is "informative" (adjusted p < 0.05).
- **S1–S3 and S3b are descriptive only:** 16 assessable events is below the protocol's 20-event
  threshold for inferential claims (Section 8), so although the decision rules are applied only
  to the composite, no claim is made for these signals (decided unattended, pending owner
  review). S1 fired for 75% of the few assessable units in both groups, a high false-alarm level
  (3.6 alarms per control); S3b fired less often for events than for controls.

### S5: why "informative" does not mean early warning

Protocol Section 4 requires that a control's firm had **no warning letter and no import-alert
addition** in [t₀ − 52 weeks, t₀ + 12 weeks]. S5 counts exactly those actions (plus OAI
inspections) in W = [t₀ − 52, t₀ − 1]. So, by construction:

- without inspections, no control can fire S5: 0/1,975 (events 19/588, 3.2%);
- every control S5 hit (80/1,975) comes from an OAI inspection.

The S5 Δ of 5.1 points is therefore largely a consequence of how controls were selected, not a
finding that regulatory actions precede recalls more often than they would by chance. The
firm-cluster bootstrap CI (−1.6 to 13.6) includes 0 even though the matched-set permutation p is
< 0.001: the S5 event hits are concentrated in a small number of firms with many recalls (see
the [event index](backtest-event-index.md)), which the firm bootstrap reflects and the
within-set permutation does not. S5 is reported as the pre-registered rule
gives it, and the robustness table marks the early-warning reading as not supported. This
property of the protocol was not noticed before the results; it is a limitation, not a
deviation, since no rule was changed.

**Post-hoc S5 comparisons without the asymmetry** (owner R-048.B2;
`results/backtest/posthoc_s5_symmetric.json`; written after the results were read, not
pre-specified, same units, windows and seeds). Part of S5's advantage is structural: 19 of 588
events vs 0 of 1,975 controls had a warning letter or import alert in W, because of control
selection. Two comparisons let both groups fire the same way:

| Post-hoc comparison | Events | Controls | Δ, points (95% CI) | Permutation p (unadjusted) |
|---|---|---|---|---|
| Registered S5 (for reference) | 54/588 (9.2%) | 80/1,975 (4.1%) | +5.1 (−1.6 to 13.6) | < 0.001 |
| S5 = OAI inspections only, both groups | 39/588 (6.6%; 4.9–8.9) | 80/1,975 (4.1%; 3.3–5.0) | +2.6 (−2.1 to 8.1) | 0.037 |
| Registered S5, events whose firm could have been a control (557 of 588) | 24/557 (4.3%; 2.9–6.3) | 73/1,603 (4.6%; 3.6–5.7) | −0.2 (−3.2 to 3.5) | 0.73 |

Once events are restricted to firms that the control rule would also have allowed, S5 fires no
more often before recalls than for controls. Restricted to inspections, a small difference
remains whose firm-bootstrap CI includes 0 and which is unadjusted for multiplicity (inspections
are also dated at their end date, which biases them earlier; D-016). **S5 is not presented as a
validated early-warning signal.** The composite with OAI-only S5 is 12.6% vs 15.3%, Δ −2.8
(−7.9 to 2.5); with the restricted events 12.2% vs 14.6%, Δ −2.4 (−6.8 to 2.2): the null
composite result does not change.

### S4 gap found after the results (D-026)

S4 looks up the product's Medicaid share by the event firm's id. For **380 of 684 events** that
id has no SDUD record for the product in quarters −8 to −1: all **96 events whose firm is
unresolved** (their id is a recall-only entity) and **284 events with a resolved firm** (for
example when the recalling firm is not the firm of the SDUD labeler). The D-023 rule then gives a
share of 0 in every quarter, so S4 cannot fire, but the event is counted as assessable with no
signal. Only 2 of 1,975 controls lack a share series, because controls are drawn from firms with
Medicaid use. Protocol step 8 says unresolved events stay in S1–S4 "when labeler codes identify
the product"; the code does not use the event's labeler codes.

- **Effect:** S4, and the composite through it, are biased **against** events. The size is
  unknown without a rerun.
- **Post-hoc description only** (`results/backtest_s4_share_coverage.json`, not a pre-specified
  analysis, no conclusion drawn): among units that do have their own share series, S4 fired for
  40/297 events (13.5%, Wilson 10.0–17.8) and 117/1,962 controls (6.0%, 5.0–7.1). This is a
  question for a pre-specified follow-up, not a result.
- **Status (owner R-048.B1):** treated as a **bug found after the results**. The registered S4
  and composite above remain the **primary** result. SA14 (pre-specified) removes the 96
  unresolved events; its composite Δ is +2.1 (−4.8 to 9.8), still "no detectable early signal".

**Post-hoc corrected S4** (`results/backtest/posthoc_s4_d026.json`, `infra/audit/backtest_s4_posthoc.py`;
**not pre-specified**, written after the results were read; units, matched sets, windows, the
3 SD / 2-point threshold, seeds, the event set and S1–S3 and S5 are unchanged). Two variants:

- **(a) Minimal fix:** a unit whose own firm-level product has no SDUD record in quarters −8..−1
  is *not assessable* for S4, instead of "0, no signal" (380 events and 2 controls).
- **(b) Corrected S4, labeler lookup:** an event's product is identified, as protocol step 8
  says, by the labeler codes of its recalled NDCs; its share is those labeler codes' SDUD units
  over the ingredient-family market. All 684 events have labeler codes; 573 have an SDUD record
  in quarters −8..−1 (the other 111 are not assessable). Controls keep their registered
  firm-level product, with the same not-assessable rule.

| | Registered S4 (primary) | (a) Minimal fix | (b) Corrected S4 (labeler lookup) |
|---|---|---|---|
| S4 events | 40/677 (5.9%) | 40/297 (13.5%; 10.0–17.8) | 63/567 (11.1%; 8.8–14.0) |
| S4 controls | 117/1,962 (6.0%) | 117/1,962 (6.0%; 5.0–7.1) | 117/1,962 (6.0%; 5.0–7.1) |
| S4 Δ, points (95% CI) | −0.1 (−3.0 to 3.0) | +7.5 (2.5 to 12.4) | +5.2 (2.1 to 8.1) |
| S4 Holm-adjusted p | 1.0 | < 0.001 | 0.002 |
| Composite events | 98/684 (14.3%) | 98/588 (16.7%; 13.9–19.9) | 117/682 (17.2%; 14.5–20.2) |
| Composite Δ, points (95% CI) | −1.0 (−7.4 to 6.0) | +1.3 (−5.7 to 8.9) | +1.8 (−4.1 to 8.6) |
| Composite permutation p | 0.53 | 0.25 | 0.30 |
| **Decision (composite)** | no detectable early signal | **no detectable early signal** | **no detectable early signal** |
| Informative signals (Holm) | S5 | S4, S5 | S4, S5 |

**Does any conclusion change?** The headline does **not**: with either correction the composite
is still "no detectable early signal", and so is the composite without inspections. What changes
is S4 on its own: post hoc, it fires more often before recalls than for controls. In (b), 26
events gained an S4 hit and 3 lost one. This is a **hypothesis for a future pre-specified test,
not a finding**: the correction was designed after the results were read; in (b) event shares are
labeler-level series while control shares are firm-level (smaller series move more, which can
make the 2-point fall easier to reach); and S4 treats a market exit as share 0, so a
business-driven exit can look like a fall. Variant (a), which keeps both groups at the firm
level, points the same way but on the 297 events that happen to have a firm-level series.

## Required analyses

| Analysis | Composite Δ, points (95% CI) | Decision | Does any conclusion change? |
|---|---|---|---|
| **S5 without inspections** (D-016): composite without OAI inspections | −1.9 (−6.4 to 2.8), p = 0.15 | no detectable early signal | No |
| **Recall set: current directory** (377 events, D-017) | +1.0 (−7.4 to 10.5) | no detectable early signal | Sign of Δ only (negative → positive); decision unchanged |
| **Without the 37 too-long-ingredient events** (D-015) | −1.8 (−8.4 to 5.3) | no detectable early signal | No |
| **Without the 22 directly affected events** (D-015) | −1.4 (−7.8 to 5.6) | no detectable early signal | No |
| **SA11** dedup vs API-equivalent counting (D-012) | −1.1 (−7.5 to 5.9) | no detectable early signal | No; 0 of 32 units in the affected matched sets change (8 affected events) |
| **SA12** per-name vs firm-level attribution (D-015) | −1.1 (−7.5 to 5.9) | no detectable early signal | No; 22 of 2,659 units change their composite result |
| **SA13** S5 with only the 638 drug-quality warning letters and OAI inspections (D-025) | −1.0 (−7.4 to 6.0) | no detectable early signal | No |
| **SA14** matched sets with a resolved event firm (588 events, D-025) | +2.1 (−4.8 to 9.8) | no detectable early signal | Sign of Δ only; decision unchanged |

- **Insufficient data:** 383 of 684 events have no firm-level FAERS series at all; S1–S3 are not
  assessable for 668 events and 1,819 controls (fewer than 5 attributed reports in B ∪ W, or a
  series too long for the API). S4 is not assessable for 7 events and 13 controls, S5 for the 96
  unresolved events. The composite is assessable for every unit (S5 or S4 always applies).
- **SA13** read **638** drug-quality letters, the expected number. Restricting S5 to them and to
  OAI inspections changed S5 for 4 events without inspections (19 → 15 hits) and no composite
  result.
- **SA14** has 588 events and 1,696 controls. All 98 event hits of the primary are in resolved
  matched sets: the 96 unresolved events cannot fire S5 and, because of D-026, cannot fire S4.

## Other sensitivity analyses (all exploratory)

| Analysis | Composite Δ, points (95% CI) | Does any conclusion change? |
|---|---|---|
| SA1 S1 probability 0.95 / 0.999 | −1.5 (−7.8 to 5.4) / −0.7 (−7.0 to 6.3) | No / No |
| SA1 S2 (MGPS) EB05 ≥ 1.5 / ≥ 3 | −1.0 (−7.3 to 6.0) / −1.0 (−7.3 to 6.0) | No / No |
| SA1 S3 ARL₀ 52 / 208 weeks | −1.3 (−7.6 to 5.7) / −1.2 (−7.5 to 5.8) | No / No |
| SA1 S4 2 SD / 4 SD | −1.0 (−7.5 to 6.0) / −0.9 (−7.2 to 6.0) | No / No |
| SA2 W = 26 weeks | +1.8 (−3.8 to 8.4) | Sign of Δ only |
| SA2 W = 104 weeks | −2.0 (−10.7 to 7.4) | No |
| SA3 publicity excluded (509 matched sets) | −2.2 (−9.7 to 6.1) | No |
| SA4 index date = enforcement report date | −1.3 (−7.2 to 5.3) | No |
| SA5 patient-perceptible reasons (294 events) | +0.1 (−9.0 to 10.3) | Sign of Δ only |
| SA5 other reasons (390 events) | −1.9 (−8.7 to 5.7) | S5 no longer Holm-informative (adjusted p = 0.13) |
| SA6 fractional attribution | not computable (D-009) | — |
| SA7 serious reports only | −0.6 (−6.8 to 6.4) | No |
| SA7 consumer reports only | +0.1 (−6.1 to 7.0) | Sign of Δ only |
| SA8 MGPS (EB05 ≥ 2) / PRR | −1.0 (−7.3 to 6.0) / −1.0 (−7.4 to 6.0) | No / No |
| SA9 sham index dates | no controls; see below | — |
| SA10 ARIMA without cleaning | −0.4 (−6.7 to 6.5) | No |

- **SA3 (publicity):** 175 events flagged (81 by an ingredient-wide FAERS surge, 7 by an FDA drug
  safety communication naming the ingredient in W, 89 nitrosamine recalls; some by more than
  one). Excluding them leaves the conclusion unchanged. SA3(b) covers FDA drug safety
  communications only: 189 in 2012–2024 (per year 26, 30, 17, 30, 21, 12, 14, 9, 10, 8, 5, 3, 4),
  61 of them naming at least one of 44 study ingredients.
- **SA9 (sham dates):** at their real dates, 98 of 624 events assessable at both dates hit; at
  placebo dates, 27. Placebo windows are by rule free of recalls, warning letters and import
  alerts, so S5 through letters cannot fire there (S5 without inspections: 19 real vs 0 sham),
  and placebo dates are earlier, when FAERS and SDUD coverage differ. The comparison is therefore
  not a clean within-firm false-alarm estimate; it is reported, not interpreted.

## Robustness of the headline claims

| Claim | Verdict | Why |
|---|---|---|
| The composite shows **no detectable early signal** | **Robust** | Same decision in all 26 analyses with controls; every Δ CI includes 0. Also unchanged under both post-hoc S4 corrections for D-026 (Δ +1.3 and +1.8, CIs include 0) and with asymmetry-free S5. |
| Δ is negative (signals fire *less* often before recalls) | **Fragile** | Sign flips in 5 analyses; no CI excludes 0. |
| Any advantage, if present, is small (below about 5–7 points) | **Robust within design** | MDE 4.7 points in the primary, 3.8–7.3 across analyses; the post-hoc corrected S4 composite Δ upper limit is 8.6 points. |
| S5 (regulatory actions) anticipates recalls | **Not supported** | Holm-informative in 25 of 26 analyses, but partly by construction of the control rule; post hoc, with events restricted to firms that could have been controls, Δ −0.2 (−3.2 to 3.5). |
| FAERS signals (S1–S3, S3b) anticipate recalls | **Not supported** | 16 assessable events; descriptive only. |
| S4 (Medicaid share drop) anticipates recalls | **Not supported (post-hoc hypothesis)** | Registered Δ −0.1 (−3.0 to 3.0), but D-026 makes S4 unable to fire for 380 events. The post-hoc corrected S4 gives +5.2 (2.1 to 8.1): worth a pre-specified test on new data, not a finding. |
| Signals that fire do so a median of about 26 weeks before the recall | **Not supported as early warning** | Conditional on the 98 events that hit (17.0 weeks availability-adjusted); controls hit at the same rate, so it is not evidence of general early warning. |
| Excluding publicity-driven events changes nothing | **Robust (partial control)** | SA3 unchanged; press announcements and general media are not captured. |

## Limitations

- **Inspection dates:** inspections are dated at their end date, because no decision date exists
  (D-016). This biases S5 toward looking earlier; the required analysis without inspections gives
  the same decision.
- **S5 and the control rule:** controls cannot have warning letters or import alerts in the window,
  so S5 compares events with a group that can only fire through inspections (above).
- **S4 market exits:** S4 treats a product with no sales as share 0, so a market exit for business
  reasons can look like a share drop, for events and controls alike (owner R-045.3). And because
  the same rule applies to a product with no SDUD record under its firm id, S4 cannot fire for 380
  events (D-026).
- **FAERS attribution:** for generics, FAERS manufacturer names often list many labelers; only
  reports that resolve to exactly one firm count, so S1–S3 were assessable for 16 events. FAERS
  reports do not establish causation; under-reporting, duplicates and stimulated reporting apply.
- **Too-long FAERS queries:** the 37 events in 15 ingredients whose firm-level series were too long
  for the API are mostly multi-manufacturer over-the-counter products, so their exclusion from
  S1–S3 is **not random**. Removing them does not change the conclusion.
- **Publicity control is partial:** SA3(b) uses FDA drug safety communications only. FDA press
  announcements and general media coverage are not captured.
- **DSC coverage:** pages for 2012–2019 were read from Wayback Machine captures linked from FDA's
  own index, because fda.gov no longer serves them. No independent count exists to verify that
  coverage is complete; the per-year counts above are what those pages list.
- **Medicaid only:** SDUD covers Medicaid, is quarterly, is restated over time and suppresses small
  cells; share shifts can reflect contracting and stockouts.
- **Regulatory actions are firm- or site-level,** not product-level.
- **Controls are not randomized,** and firms without recalls may differ in size and market share.
- **Selection by data availability:** events lacking identifiers were excluded and counted.
- **Synthetic vs real data:** this backtest uses only public, real regulatory and utilization
  records. Behavioral signals (switchback, discontinuation, add-on therapy) exist only in the
  synthetic Phase 6 layer with fictional manufacturers and are never computed for real firms.

## Deviations that apply

D-006, D-008, D-009, D-011–D-017, D-019, D-020, D-023, D-024 and D-025 were logged before any
outcome result. **D-026** was found after the results; it is treated as a bug, the registered
result stays primary and the corrected S4 is reported as a post-hoc analysis (D-031). Full text in
[deviations.md](deviations.md).

## Files

| What | File |
|---|---|
| Primary metrics, required analyses, flags, selection counts | `results/backtest/primary.json` |
| Every sensitivity analysis and its conclusion check | `results/backtest/sensitivity.json` |
| Every event and control with its signals | `results/backtest/units_primary.json` |
| Per-event timeline charts (684) | `results/backtest/timelines/*.svg` |
| D-026 diagnostic (post hoc) | `results/backtest_s4_share_coverage.json` |
| D-026 corrected S4 (post hoc) | `results/backtest/posthoc_s4_d026.json` |
| S5 without the control-selection asymmetry (post hoc) | `results/backtest/posthoc_s5_symmetric.json` |
| Generated tables | [backtest-results-tables.md](backtest-results-tables.md) |
| Event index with FDA source links | [backtest-event-index.md](backtest-event-index.md) |
| Analysis map (pre-registered metric → code) | [backtest-analysis-map.md](backtest-analysis-map.md) |
