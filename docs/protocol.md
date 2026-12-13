# Backtest protocol (pre-registration)

- **Version:** 1 (tag `protocol-v1`)
- **Date:** 2026-12-08
- **Status:** registered **before** any outcome data was downloaded or examined
- **Changes:** any change after tagging is logged in [`docs/deviations.md`](deviations.md)
  **before** the changed analysis is run, with the reason. This file is not edited after the tag
  except to add a pointer to the deviation.

## 0. Pre-registration statement

At the time of tagging, the repository holds no recall, adverse-event, utilization, or regulatory
records. The only openFDA call so far (Phase 0) requested one enforcement record with `limit=1` to
check that the API key worked. The code read only the HTTP status code; the response body was never
parsed, stored, or viewed. The research for `docs/landscape.md` and `docs/literature.md` read
published papers and product pages, not recall data sets.

The methods below were chosen from the literature (`docs/literature.md`) and from source
documentation, without reference to any specific recall outcome. Named historical episodes in the
literature (for example nitrosamine impurities in sartans) are known to the authors in general
terms. Section 9 therefore pre-specifies a sensitivity analysis that excludes high-publicity
episodes, rather than cherry-picking events.

**Outcome information already seen, disclosed in full.** The landscape research read three
sources that touch real recall history:
- Gagne et al. 2018 (Sentinel) describes a fall in metoprolol ER starts during generic-manufacturer
  recalls in 2008–2009.
- The Budeprion XL 300 mg case was withdrawn in 2012.
- The FDA FY2024 *Report on the State of Pharmaceutical Quality* has an aggregate recall section,
  which was **not** read; only its introduction and contents were.

Both named episodes predate the index period (2014–2024), so neither can enter the event set. No
recall in the index period has been examined.

## 1. Question

> For real Class I and Class II recalls of multisource oral solid generic drugs, did any public
> signal rise **before** the recall more often than it did, over the same calendar window, for
> comparable products from manufacturers that had no recall? If so, by how many weeks?

"No detectable early signal" is a valid outcome and will be reported as prominently as a positive
one. A signal here means a *signal for review*. It is not evidence that a product was defective, and
nothing in this analysis assigns a behavioral score to a real manufacturer.

## 2. Data sources and study period

| Source | Used for | Granularity |
|---|---|---|
| openFDA drug enforcement | Recall events (cases) and recall exclusion for controls | Recall record (`event_id`, `recall_number`) |
| openFDA drug adverse events (FAERS) | Signals S1–S3 | Report, aggregated to week by `receivedate` |
| Medicaid State Drug Utilization Data (SDUD) | Signal S4; multisource eligibility | NDC × state × quarter |
| FDA warning letters | Signal S5; control exclusion | Letter (issue date) |
| FDA import alerts | Signal S5; control exclusion | Firm added to alert (date) |
| FDA inspection classification data | Signal S5 | Inspection (classification decision date) |
| openFDA NDC directory, DailyMed SPL, RxNorm, Orange Book | Product identity: ingredient, dosage form, route, generic status | Product / NDC |

- **Index period:** recalls with `recall_initiation_date` from **2014-01-01 to 2024-12-31**. The start
  leaves a full 104-week look-back inside the data. The end leaves the 12-week post-period and
  utilization reporting lags inside the data.
- **Snapshot:** all sources are downloaded once in Phase 2. The snapshot date and source versions are
  recorded in `data/MANIFEST.json` and in every results file. No source is re-downloaded after
  results have been examined, except through a logged deviation.

## 3. Unit of analysis and case (event) selection

Applied in this order. A count at each step is reported as an exclusion flowchart.

1. **Records:** openFDA enforcement records with `product_type = "Drugs"` and
   `classification` in {`Class I`, `Class II`} whose `recall_initiation_date` falls in the index
   period.
2. **Generic:** the product resolves (via `openfda.application_number`, or else via NDC → NDC
   directory, in Phase 3) to an application number beginning `ANDA`. Records that cannot be resolved
   are excluded and counted.
3. **Oral solid:** route `ORAL` and a dosage form in the tablet or capsule families (any form whose
   name begins `TABLET` or `CAPSULE`, from the NDC directory). The dosage-form family
   (tablet or capsule, with modified-release forms kept separate from immediate-release) is part of
   the product definition.
4. **Single ingredient:** exactly one active ingredient (RxNorm ingredient RxCUI). Combination
   products are excluded in v1.
5. **Product-quality reason:** `reason_for_recall` is classified by the deterministic keyword table
   in Appendix A. Records whose only category is *labeling/packaging text* are excluded. All other
   categories are kept.
6. **Multisource:** in the 4 calendar quarters before the index quarter, SDUD shows Medicaid
   utilization for the same ingredient and dosage-form family under **at least 2 other labelers**
   (labeler = NDC labeler code, resolved to a firm in Phase 3).
7. **Event definition:** records are grouped by FDA's `event_id` and then by (recalling firm,
   ingredient, dosage-form family). Groups for the same firm and product whose initiation dates fall
   within 180 days of each other are merged into one **event**. The **index date** *t₀* is the
   earliest `recall_initiation_date` in the event.
8. **Firm resolution:** the recalling firm must resolve to a single firm entity (Phase 3 rules:
   exact identifiers, then transparent normalization and fuzzy rules). Ambiguous matches stay
   unlinked. Unresolved events are kept for signals S1–S4 when labeler codes identify the product,
   but are "not assessable" for S5.

**All eligible events are analyzed.** There is no sampling and no cap.

## 4. Controls

For each event (ingredient *I*, dosage-form family *D*, index date *t₀*):

- **Eligible control products:** (firm *F*, *I*, *D*) where *F* had SDUD utilization for *I*/*D*
  in the 4 quarters before *t₀*, and **in the window [*t₀* − 52 weeks, *t₀* + 12 weeks]** *F* had:
  no Class I or II recall of any product, no warning letter, and was not added to an import alert.
- **Selection:** up to **3** controls per event, drawn at random from the eligible set with seed
  `20261208` (a numpy `Generator` keyed by the event's sorted position). Each control receives the
  **same index date *t₀*** as its event. Because cases and controls share the ingredient and the
  calendar window, ingredient-wide trends and publicity affect both equally.
- A control may serve more than one event, and every use is counted. An event with no eligible
  control is kept for case-only descriptions and noted, and is excluded from matched comparisons.

## 5. Time windows

Weeks are 7-day blocks counted back from *t₀*. Week −1 ends the day before *t₀*.

| Window | Weeks | Use |
|---|---|---|
| Baseline **B** | −104 to −53 | Fit expected levels (ARIMA training, CUSUM rate, SDUD baseline) |
| Detection **W** | −52 to −1 | A signal counts only if it fires here |
| Post **P** | 0 to +12 | Descriptive only (stimulated reporting after recall) |

Every signal is computed only from data dated within or before the week being evaluated (FAERS by
`receivedate`, SDUD by quarter, regulatory actions by issue or decision date). No later information
is used.

## 6. Signal definitions

FAERS attribution rule (S1–S3): a report counts for (*F*, *I*) if a drug on the report has
`drugcharacterization = 1` (suspect), contains ingredient *I*, and its `patient.drug.openfda.
manufacturer_name` resolves to **exactly one** firm, *F*. For generics this field is derived from
the NDC labeler code and often lists many labelers, so many reports will not be attributable. This
is a known, reported limitation (sensitivity analysis SA6 uses fractional attribution instead). Only
the latest version of each `safetyreportid` is counted, which is openFDA's default.

**Assessability:** a FAERS-based signal is *assessable* for a product only if at least 5 attributed
reports fall in B ∪ W. Otherwise the result is **insufficient data**. That is reported as its own
category and is not counted as "no signal".

| ID | Signal | Fires when (primary threshold) |
|---|---|---|
| **S1** | FAERS weekly count anomaly: BigQuery ML `ARIMA_PLUS` trained on B, with `ML.DETECT_ANOMALIES` applied to W passed as new data. Settings fixed now: `DATA_FREQUENCY='WEEKLY'`, `CLEAN_SPIKES_AND_DIPS=TRUE` and `ADJUST_STEP_CHANGES=TRUE` (these clean the *baseline* only, so the expected level is robust; W is never part of training), `DECOMPOSE_TIME_SERIES=TRUE`, no holiday region, all other options default | Any week in W has `anomaly_probability ≥ 0.99` **and** a count above `upper_bound` |
| **S2** | Within-ingredient disproportionality, **shrinkage information component** (Norén, Hopstadius & Bate 2013; BCPNN-type). For each of 4 non-overlapping 13-week blocks in W, among attributed reports for ingredient *I*: *a* = reports for *F* with any **quality-related preferred term** (Appendix B), *b* = reports for *F* without one, *c* and *d* = the same for all other firms of *I*. O = *a*, expected E = (*a*+*b*)(*a*+*c*)/(*a*+*b*+*c*+*d*). IC = log₂((O + ½)/(E + ½)). IC025 is the exact 2.5% quantile of the Gamma(shape O + ½, rate E + ½) posterior, on the log₂ scale | Any block with **IC025 > 0 and O ≥ 3** |
| **S3** | Poisson CUSUM on weekly attributed counts: λ₀ = mean weekly count in B (floor 0.1), designed to detect λ₁ = 2λ₀, with k = (λ₁ − λ₀)/ln(λ₁/λ₀) and h chosen by simulation for an in-control ARL of 104 weeks | Any alarm in W |
| **S4** | SDUD market-share shift: share = units(*F*, *I*, *D*) / units(all firms, *I*, *D*), summed over states, per quarter | In any of quarters −4 to −1, the share falls by more than **3 SD** of the baseline quarter-to-quarter changes (quarters −8 to −5) **and** by at least 2 percentage points |
| **S5** | Regulatory action against firm *F* (any product or site of the resolved entity): a warning letter issued, an import alert addition, or an inspection classified *Official Action Indicated* | Any such action dated in W |
| **Any** | Composite: S1 ∨ S2 ∨ S3 ∨ S4 ∨ S5 | Any component fires |

Secondary signal, reported without entering the composite: **S3b**, continuous Poisson MaxSPRT
(Kulldorff et al. 2011; Kulldorff & Silva 2017) on weekly attributed counts across W. The expected
count μ comes from the B rate. LLR = (μ − c) + c·ln(c/μ) when c > μ, else 0. Settings: one-sided
α = 0.05, minimum events to signal M = 1, and surveillance length T = the expected count over W. The
critical value is computed exactly, and the solver is unit-tested against Kulldorff & Silva (2017)
Table 1.

Method choice and test oracles are recorded in ADR 0002. S2 uses the shrinkage IC because its exact
and approximate credibility limits are published (Norén et al. 2013, §3.1), which gives verifiable
unit tests. MGPS (DuMouchel 1999) is kept as sensitivity analysis SA8. Its usual EB05 ≥ 2 threshold
is a widely used convention, but no primary source for it could be verified, and the MGPS
implementation is checked against the openEBGM R package rather than a published worked example.

**First signal date** for an event or control is the end date of the earliest week (S1, S3), block
(S2), quarter (S4), or action (S5) that fires.

## 7. Outcomes (metrics)

Let *E* be the assessable events and *C* the assessable controls (assessable for the composite =
assessable for at least one component).

1. **Hit rate** H_E = share of *E* with the composite signal in W, with a Wilson 95% CI.
2. **False-alarm proportion** H_C = the same for *C*, with a Wilson 95% CI. Also reported as false
   alarms per product-year (alarms in W divided by control product-years observed).
3. **Primary estimand: excess hit rate Δ = H_E − H_C.** The 95% CI comes from a cluster bootstrap
   resampling **firms** (10,000 resamples, seed `20261208`), because one firm can contribute several
   events.
4. **Lead time** among events that hit = (*t₀* − first signal date) in weeks. Median with a
   cluster-bootstrap 95% CI. It is reported two ways:
   - **data-date lead time** (primary);
   - **availability-adjusted lead time**, which delays each signal by its source's publication lag:
     FAERS quarterly with a 13-week lag, SDUD 26 weeks, regulatory 0 weeks (or the posting date if
     the source records it). Phase 2 will verify these assumed lags and log any difference.
5. **Per-signal** H_E, H_C, Δ and lead time for S1–S5 (and S3b).
6. **Per-event timeline chart:** weekly FAERS counts, signal firings, regulatory events, and SDUD
   share, with *t₀* marked.

## 8. Inference, multiplicity, and decision rules

- **Primary test:** the composite Δ. Its p-value comes from a matched-set permutation test that swaps
  event and control labels within each matched set (10,000 permutations, seed `20261208`).
  Two-sided α = 0.05.
- **Secondary tests:** Δ for each of S1–S5 (5 tests), with Holm correction at family-wise α = 0.05.
  S3b and every sensitivity analysis are **exploratory** and are not adjusted.
- **Decision rules, fixed now:**
  - **Early signal present** if the composite Δ has a 95% CI lower bound **> 0** and permutation
    p < 0.05.
  - **No detectable early signal** if the CI includes 0. The minimum detectable Δ at the achieved
    sample size (80% power, α = 0.05) is reported alongside, so the reader knows how small an effect
    the study could have missed.
  - **Signal type informative** only if its Holm-adjusted p < 0.05.
  - A Δ that is **negative** with a CI upper bound < 0 is reported as such (signals fire *less*
    before recalls than for controls).
- **Small samples:** if fewer than **20** assessable events remain, results are reported
  descriptively only, with no inferential claim, and Section 8 decision rules are not applied.
- Lead time is reported only for events that hit, and is never averaged over misses.

## 9. Sensitivity analyses (all exploratory, all reported)

| ID | Change |
|---|---|
| SA1 | Thresholds: S1 probability 0.95 and 0.999; S2 EB05 ≥ 1.5 and ≥ 3; S3 ARL₀ 52 and 208 weeks; S4 2 SD and 4 SD |
| SA2 | Windows: W = 26 weeks; W = 104 weeks (baseline shifted to weeks −156 to −105) |
| SA3 | **Publicity / stimulated reporting:** exclude events (and their controls) where (a) the ingredient-level FAERS weekly count across all firms in W exceeds 3× the B median in any 4-week span, or (b) FDA issued a press announcement or drug safety communication naming the ingredient in W, or (c) the recall reason category is nitrosamine impurity |
| SA4 | Index date = `report_date` (public enforcement report) instead of `recall_initiation_date` |
| SA5 | Subgroups by recall reason: *patient-perceptible* (dissolution, potency, content uniformity, contamination, physical defect, mix-up) vs other |
| SA6 | FAERS attribution: fractional (1/k for reports attributed to k firms) instead of unique-only |
| SA7 | FAERS restricted to serious reports (`serious = 1`); separately, consumer-reported only (`primarysource.qualification = 5`) |
| SA8 | Disproportionality with MGPS (EB05 ≥ 2, N ≥ 3; two-component gamma-mixture prior fitted to (N, E) over all (firm, ingredient) cells per block) instead of the shrinkage IC; also PRR ≥ 2 with ≥ 3 cases and χ² ≥ 4 (Evans et al. 2001) |
| SA9 | **Sham index dates** (after Hoffman et al. 2014): each event's own firm and product are re-analyzed at a placebo index date drawn uniformly (seed `20261208`) from dates at least 104 weeks before *t₀* with no Class I/II recall, warning letter or import alert for that firm in the placebo [−52, +12]-week window. The hit rate at sham dates is a within-firm false-alarm estimate |
| SA10 | ARIMA_PLUS with `CLEAN_SPIKES_AND_DIPS=FALSE` and `ADJUST_STEP_CHANGES=FALSE` |

## 10. Known limitations and biases (stated in advance)

- **Spontaneous reports:** under-reporting, duplicates, the Weber effect, and *stimulated reporting*
  after publicity or regulatory action. Reports do not establish causation, and counts are not
  incidence.
- **Manufacturer attribution in FAERS is weak for generics** (Section 6). Expect many "insufficient
  data" results. That is a finding about the data, not a failure of the method.
- **SDUD covers Medicaid only**, is quarterly, is restated over time, and suppresses small cells.
  Share shifts can reflect contracting and stockouts rather than quality.
- **Regulatory actions are firm- or site-level**, not product-level, so S5 cannot be specific to one
  product.
- **Recall initiation date** is set by the firm. FDA classification and public posting come later
  (SA4).
- **Controls are not randomized.** Firms with no recall in the window may differ systematically, for
  example in size or market share.
- **Selection by data availability:** events lacking identifiers are excluded and counted, which may
  bias toward better-documented firms.

## 11. Reproducibility and outputs

- `make backtest` rebuilds everything from the Phase 2 snapshot. Results go to
  `results/backtest/*.json`, stamped with provenance (commit, clean tree, snapshot date, seeds).
- Outputs: the exclusion flowchart counts, the event and control tables (public regulatory fields
  only), per-signal and composite metrics with CIs, the lead-time distributions, the sensitivity
  table, and per-event timelines.
- `docs/backtest-results.md` reports every pre-specified analysis, including null and negative
  results, and lists every deviation.

## Appendix A — recall reason categories (deterministic, case-insensitive)

Phase 2 implements these rules exactly as regular expressions, with unit tests. Every matching
category is stored. The **primary category** is the first match in the table order below, and it is
used only for subgroup labels. Exclusion (step 5) applies only when **labeling/packaging text** is
the *only* category matched.

| Category | Pattern (substring or regex) |
|---|---|
| nitrosamine impurity | `nitros`, `NDMA`, `NDEA`, `NMBA`, `NDIPA`, `NEIPA` |
| other impurity / degradant | `impurit`, `degradant`, `unknown peak`, `related compound` |
| dissolution | `dissolution` |
| potency | `subpoten`, `superpoten`, `assay`, `potency`, `out of specification.*(assay|content)` |
| content uniformity | `uniformity`, `content uniform`, `blend uniform` |
| contamination | `contamina`, `foreign (matter|material|substance|particle|tablet|capsule)`, `microbial`, `mold`, `particulate`, `cross-contam` |
| physical defect | `broken`, `chipped`, `crack`, `split`, `oversized`, `thick`, `discolor`, `odor` |
| CGMP / manufacturing | `CGMP`, `cGMP`, `good manufacturing`, `manufacturing practice`, `stability` |
| mix-up / wrong product | `mix-?up`, `wrong (drug|tablet|capsule|strength|product)`, `commingl` |
| labeling / packaging text | `label`, `mislabel`, `missing (information|lot|expir)`, `incorrect (expir|NDC|lot)`, `packag` |
| other | (no rule matched) |

## Appendix B — quality-related MedDRA preferred terms (signal S2)

`Drug ineffective`, `Drug effect decreased`, `Therapeutic product effect decreased`,
`Therapeutic response decreased`, `Drug effect less than expected`, `Product quality issue`,
`Product substitution issue`, `Product contamination`, `Product odour abnormal`,
`Product colour issue`, `Product physical issue`, `Drug level decreased`, `Drug level increased`.

Phase 2 checks only that each term exists *verbatim* as a value of `patient.reaction.reactionmeddrapt`
(an existence check by exact name, not by examining counts). A term that does not exist is fixed to
the nearest exact MedDRA PT name and logged as a deviation. No term is added or removed on the basis
of counts or results.

## Deviations (pointers only; full text in `docs/deviations.md`)

Every entry was logged before any outcome data was examined.

| ID | Section | Pointer |
|---|---|---|
| D-006 | 6 | FAERS unique attribution implemented with count queries (`AND NOT`), clauses evaluated per report |
| D-008 | 6 (S5) | S5 import alerts = 66-40 and 99-32; manual access |
| D-009 | 9 (SA6) | SA6 not computable from aggregate FAERS; listed series dropped |
| D-011 | 3, 4, 6 | FAERS series rejected by the API as too long (ibuprofen, acetaminophen `quality` variants); affected events and controls listed in `docs/faers-query-too-long-impact.md` |
| D-012 | 6, 9 | Those series computed from openFDA bulk files. **Decided by the owner on 2026-12-09, before any outcome data was examined:** the primary analysis uses `api_equivalent` counts (every record, as the API counts). One-record-per-`safetyreportid` dedup is a new sensitivity analysis, **SA11**. Phase 5 reports whether any conclusion for the affected events changes between the two rules |
| D-014 | 7.4 | Publication lags verified; no change. FAERS lag counted from quarter end; warning letters use posting date; inspections have no posting date (lag 0, stated limitation) |
| D-015 | 6, 9 | FAERS attribution resolved at firm level: a report counts for *F* when all the ingredient's maker names on it, in any spelling, resolve to *F* (primary). Per-name attribution (Phase 2 series) is new sensitivity analysis **SA12**; Phase 5 reports whether any conclusion changes. Firm-level queries too long for the API (15 mostly multi-manufacturer OTC ingredients, 37 of 684 events) are not assessable for S1–S3 in the primary; Phase 5 reports primary results with and without those events and states the exclusion is not random |
| D-016 | 3, 6, 9 | Phase 3 operational clarifications: inspection date = end date (no decision date exists; biases S5 toward looking earlier), so **S5 without inspections is a required Phase 5 analysis**; generic, single-ingredient, multisource, event chaining and S5 assessability rules made explicit |
| D-017 | 3 | Steps 2–3 recover generic status (RxNav NDC history) and dosage-form family (RxNorm, committed mapping table) for NDCs no longer in the current directory; validated at 98.3% (ANDA) and 98.9% (family); recovered set primary (684 events), current-directory set (377) is the sensitivity analysis |
| D-013 | 6, 9 | Bug fixed before any outcome data: reaction terms in the bulk method now match ignoring case, as the API does (the first run undercounted `quality` variants). Validation also requires 99% agreement within every variant, not only overall (owner, 2026-12-10). Counts recomputed from a fresh extraction |
| D-023 | 3–9 | Phase 5 operational clarifications (units, controls, assessability, S1 models, S4 missing quarters, S5 scope, SA1–SA11 details) and the SA3(b) source: FDA drug safety communications only (press announcements not captured), title matching rule; logged before `analysis-v1` |
| D-024 | 6, 7 | Bug: S3b MaxSPRT critical value too slow on large counts (same numbers after the fix); S1 detections reused when series and SQL are identical; `analysis-v1` stopped without results, rerun as `analysis-v1.1` |
| D-025 | 6, 8 | New exploratory sensitivity analyses SA13 (S5 with drug-quality warning letters and OAI inspections only) and SA14 (matched sets with a resolved event firm); logged before any outcome result |
| D-026 | 3 (step 8), 6 (S4) | Found after results: S4 cannot fire for 380 of 684 events whose own product has no SDUD share series under its firm id (all 96 unresolved events among them) but counts them as assessable; not fixed, blocked pending owner review |
