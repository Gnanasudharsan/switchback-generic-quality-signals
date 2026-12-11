# FAERS manufacturer-name variants and firm-level attribution (R-016.2, D-015)

This page gathers the variant measurement, the decision it led to, and how Phase 5 reports it.
The full deviation text is D-015 in [deviations.md](deviations.md).
Every number here comes from these results files:
- `results/faers_name_variants.json` (written by `switchback measure-name-variants`);
- `results/faers_name_variants_breakdown.json` (written by `infra/audit/faers_variant_breakdown.py`).

FAERS reports do not establish causation, and counts are not incidence. Pairs are identified by
ingredient and firm id only. These counts are a check on the counting method, not a signal about
any firm.

## 1. What the variant measurement found (R-016.2)

### The problem

Phase 2 counted a report for a manufacturer name *n* of ingredient *I* only when two things held:
- the report names *n*, spelled exactly as in today's NDC directory;
- the report names none of *I*'s other current names.

The counts were then summed per firm. But openFDA also attaches older or differently spelled
manufacturer names, and today's directory does not list those spellings.

### Two ways of counting

R-016.2 compared two ways of counting each (ingredient, maker firm) pair over 2004–2025. It used
suspect-drug reports and variant `all`, and asked only for totals: no daily series, signal or
outcome was examined.
- **Per-name** is the Phase 2 method, summed over the firm's current names.
- **Firm-level** counts a report when it names any spelling of the firm and no spelling of
  another maker firm.

### How many pairs have spelling variants

| | Pairs |
|---|---|
| (ingredient, maker firm) pairs | 7,447 |
| The firm itself has variant spellings | 3,421 |
| Another maker of the ingredient has variant spellings | 7,422 |
| Measured | 5,946 |
| Not measurable: the query is longer than openFDA accepts (15 ingredients, mostly over the counter) | 1,501 |

### How much the counts change

**Reports (measured pairs):**

| | Reports |
|---|---|
| Per-name total | 3,371,317 |
| Firm-level total | 3,297,014 (−2.2%) |
| Missed by per-name counting: the firm appears only under a variant spelling | 36,523 (1.1%) |
| Wrongly counted as unique: the report also names another maker under a variant spelling | 142,243 (4.2%) |

**Pairs that change:**

| | Pairs |
|---|---|
| Changed at all | 795 of 5,946 (601 down, 194 up) |
| Material (at least 5 reports under either method) | 740 |
| Material pairs that changed by 10% or more | 362 of 740 (252 down, 110 up) |
| Material pairs that went from 0 | 33 |
| Material pairs that went to 0 | 19 |

### The mechanisms

- **A firm can exclude itself.** A firm with two current names never has a "unique" report
  that names both of them. For example, one metoprolol maker (`F39bc3180b8`) has 0 reports
  per-name and 22,780 at firm level.
- **Other makers escape the exclusion.** A report naming another maker under a variant spelling
  is not excluded, so it counts as unique. For example, every one of the 26,575 per-name reports
  of one finasteride maker (`F8b71304a3c`) also names another maker under an older spelling.
  Its firm-level count is 0.
- **Variant-only reports are missed.** One emtricitabine maker (`F10d733a4e1`) gains 19,838
  reports that name it only under a variant spelling.

### Most affected ingredients (by total absolute change, measured pairs)

| Ingredient | Pairs | Per-name | Firm-level |
|---|---|---|---|
| apixaban | 6 | 156,490 | 125,082 |
| metoprolol | 52 | 4,962 | 31,917 |
| finasteride | 29 | 32,955 | 6,301 |
| emtricitabine | 3 | 29,005 | 45,381 |
| phenylephrine | 29 | 97,274 | 90,447 |
| amlodipine | 42 | 13,026 | 10,988 |
| oxycodone | 27 | 86,871 | 81,821 |
| levothyroxine | 25 | 71,918 | 68,385 |
| caffeine | 34 | 9,696 | 12,796 |
| folic acid | 25 | 4,798 | 3,739 |

The ten pairs with the largest change are listed in the breakdown file, under
`top_pairs_by_abs_change`.

## 2. Why D-015 was chosen, who approved it, and when it was logged

### Why

Protocol Section 6 already defines attribution as the report's manufacturer names resolving to
**exactly one firm**. The per-name series only approximate that rule, and the measurement shows
the approximation fails in both directions. The errors are also large and uneven between firms:
362 material pairs moved by 10% or more. So an error from per-name counting would not be a
uniform undercount, and it could create or hide a signal for one firm.

Re-querying at firm level applies the protocol's own definition:
- one `count=receivedate` query per (ingredient, firm, variant), with the same clauses as Phase 2;
- firm-level spellings come from firm resolution (ADR 0004).

### Who approved it, and when

The owner approved it on 2026-12-10. Asked "Adopt firm-level FAERS attribution (D-015) before
tagging phase-3?", the owner answered "Yes, before the tag" (ledger R-020.1).

For the 15 ingredients whose queries are too long, the owner decided on 2026-12-10 (R-022.1)
to keep the default:
- those firm-level series are not assessable for S1–S3 in the primary analysis (37 of the
  684 primary events);
- their per-name counts stay in SA12;
- the D-012 bulk exception is not extended.

### Logged before any firm-level series was fetched

The D-015 row was written to `docs/deviations.md`, and its pointer to `docs/protocol.md`, at
**2026-12-10 17:31:20** (file modification time).

`switchback faers-firm-series` started at **17:32:28**. That time is taken from the process start
and from when its log file was created.

No HTTP cache file was written between 17:20 and 17:31:20, so no firm-level answer existed when
D-015 was written.

The D-015 text was committed after the run had started, together with this page. The ordering
evidence is the set of timestamps above, not the commit time.

## 3. Primary series or sensitivity analysis, and how Phase 5 reports it

**D-015 changes the primary FAERS series.**

| Analysis | Attribution | Source of counts |
|---|---|---|
| Primary (S1–S3) | Firm-level unique attribution (`attribution = 'firm_unique'` in `int_faers_daily_by_firm` and `fct_faers_weekly_by_firm_product`) | Pairs whose firm-level query differs: new queries (`raw_openfda.faers_firm_series` / `faers_firm_daily`). Pairs whose firm-level query equals the per-name query: the Phase 2 counts, reused unchanged |
| Sensitivity, **SA12** (new) | Per-name attribution, the Phase 2 method (`attribution = 'name_unique'`) | The Phase 2 series, including the D-012 bulk counts |

Ingredient-level series (`attribution = 'ingredient'`) are unchanged.

**What Phase 5 reports:**
- whether any conclusion changes between firm-level and per-name attribution, per event:
  - whether the signal fired or not;
  - the first signal date;
  - the primary composite result.
- the events whose firm-level series were too long for the API, as not assessable for S1–S3 in
  the primary analysis. Their per-name results appear under SA12.
- the primary results both with and without the 37 events in the too-long ingredients. The
  limitations state that these ingredients are mostly multi-manufacturer OTC products, so the
  exclusion is not random.
- the 22 events that actually have a too-long firm-level series: 19 of the 37 for every
  variant, plus 3 for the quality variants only (1 bupropion, 2 gabapentin). The other 18 of
  the 37 belong to firms with no FAERS series at all (`results/faers_too_long_events.json`).
- the D-012 counting rule (`api_equivalent`; SA11 dedup) for per-name bulk series, unchanged.

Firm-level counts inherit firm-resolution error. Test B-cubed precision is 0.984 and recall is
0.967 under the same-characters truth; under strict truth they are 0.953 and 0.968
(`results/entity_resolution.json`, `evaluation.test.all`).
