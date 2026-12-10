# Phase 3 — every failed step

This file lists every step in Phase 3 that failed. That covers non-zero exits, failed Dataform tables
or assertions, and checks that showed a method was wrong. It also lists my own mistakes found
during the phase. It was finalized with the Phase 3 release commit (2026-12-10).

| # | Step (command) | Cause | Effect on data or commits | Fix |
|---|---|---|---|---|
| 1 | Trial firm resolution (`switchback resolve-firms`, first runs) | Bridge clusters. Unrelated firms (Direct Rx, Preferred, Aurobindo) merged through junk "names" ("C", "V", drug names typed as labeler names) and through one mistyped DUNS | None. Nothing was loaded or committed from the trial | Junk-name rule (short keys and drug/ingredient names never link by name); identifier links require a name consistent with the identifier's most common name; tests for both (ADR 0004) |
| 2 | Trial firm resolution, fuzzy rule | A per-spelling fuzzy attach could join two firms through different spellings | None (trial) | Fuzzy decision made per firm, with a margin; ambiguous cases stay unlinked |
| 3 | Evaluation bootstrap (`evaluate.py`) | Confidence interval [0.20, 0.25] around a precision of 0.74. Resampled firms were paired with their own copies | None (trial numbers only) | Additive per-firm terms (true positives, pairs, B-cubed sums) resampled by firm |
| 4 | Evaluation, strict truth | Most "false positives" were one company at different sites (FEIs), which the identifier truth calls different firms | None | Added same-characters truth and B-cubed metrics; strict truth still reported |
| 5 | FAERS manufacturer names (`faers_names.observed_names`) | 301 of 308 ingredients hit the API's 1,000-name limit, because co-medication makers fill the list. A firm's rare spelling could be missing for its own ingredient | None. Found before the variant measurement ran | The variant plan pools spellings across all ingredients (`variants.plan`); test added |
| 6 | First Dataform build (`dataform run --tags=models`) | Exit 1. `int_recall_units` used a correlated subquery that BigQuery rejects. Five assertions failed on real data facts: inspections repeat per product type; a product NDC is listed twice; 49 SDUD rows carry the wrong labeler code; 11,563 SPL entries have no name; one warning letter was posted 24 days before its issue date | No downstream tables. Sandbox tables only, rebuilt by the next run | Join instead of subquery; staging grains corrected; data facts documented in the data catalog |
| 7 | Second Dataform build | Exit 1 with two syntax errors: `GROUPS` is a reserved word (CTE name) and a `WHERE` was placed before a `JOIN`. One assertion failed: 13 recall units had NULL `eligible` because an empty application list came through as a NULL array | As above | CTE renamed; clause order fixed; `IFNULL(..., [])` |
| 8 | Third Dataform build | Assertion failed: RxNorm NDC lists map 94 levothyroxine + liothyronine products to levothyroxine alone | As above. Without the check, these would have entered single-ingredient SDUD markets | An NDC is single-ingredient only if the NDC directory also lists one active ingredient (recalls, SDUD, `dim_product`; D-016) |
| 9 | Labeler role, first rule (`dim_product`) | No product was classed as a repackager. openFDA sets `is_original_packager` only when it is true, never false | Sandbox table only | Missing flag on a harmonized product means repackager or relabeler. Validated in R-017.2: 0.17% error on 12,064 products with a known answer |
| 10 | `make models` (`switchback build-models`) | Exit 0 but only 2 of 31 tables reported. I first blamed the Node pipe and stdin, which was wrong. The cause was my own reuse of `feasibility.scrub()`, which cuts text to 300 characters, so the log was truncated | None. The tables were built every time; only the summary was wrong, and no results file was committed from it | `models.redact()` (no truncation, tested); the build refuses to continue if fewer than the expected number of tables are reported |
| 11 | `make models` summary (`results/models_build.json`) | After the primary recall set became a variable, the "current" flowchart's last step read the primary flag, so it showed 1,235 instead of 582 | Fixed before the results file was committed | Query reads `eligible_current`; the flowcharts are named `..._current` and `..._recovered` |
| 12 | Lint and type checks (several) | Long lines, invalid `# fmt: skip` placements, an untyped `close()` call, a test expecting the wrong sort order | None | Fixed before each commit; `make lint` clean |

Not failures, but recorded here for completeness. These were method choices made during the phase:
- D-016 (operational clarifications; inspection end date);
- D-017 (recovered recall eligibility, both agreement checks passed);
- R-017.2 (repackager rule kept).
