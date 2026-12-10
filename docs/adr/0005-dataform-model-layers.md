# ADR 0005: Dataform model layers, product identity rules, and assertions

- Status: accepted
- Date: 2026-12-10
- Evidence: [`results/models_build.json`](../../results/models_build.json), `dataform/`,
  `switchback/models.py`

## Context
Phase 3 must turn the raw tables into the marts that Phases 5–8 read. The constraints:
- the BigQuery sandbox (tables only, `CREATE OR REPLACE`, 60-day expiry);
- the pre-registered case definition (protocol Section 3);
- a build that is re-runnable from scratch with one command.

## Decision
1. **Three datasets, tables only.**
   - `sb_staging`: one cleaned table per raw table.
   - `sb_intermediate`: joins and rules.
   - `sb_marts`: what later phases read.

   Assertions go to `sb_assertions`. Raw tables are Dataform `declare`s and are never written.
   Every action is tagged `models`; the Phase 0 spike is tagged `spike`, so the two never run
   together.
2. **`make models`** runs `switchback build-models`. It rebuilds every `models` action with
   `--full-refresh` and fails on any failed table or assertion. It then writes
   `results/models_build.json`: action counts, row counts, the protocol step counts and coverage.
3. **Shared rules live in `dataform/includes/rules.js`:**
   - the dosage-form family, from the NDC directory form or the RxNorm form;
   - the 11-digit NDC (mirrors `normalize_ndc11`);
   - the product NDC;
   - the quarter index.
4. **Product identity**, in this order:
   1. NDC.
   2. NDC directory product (primary listing per product NDC).
   3. Labeler code → firm (ADR 0004).
   4. Ingredient. This comes from RxNorm, via RxNav ndcstatus with current and historical RxCUIs,
      or via the scope NDC lists. It is accepted only when the NDC directory also lists one
      active ingredient.
   5. Dosage form and family.
   6. Strength.
   7. Orange Book TE code. This is taken from the application, and only when all of the
      application's products share one code.

   The labeler role is one of: repackager or relabeler, manufacturer, labeler that does not
   manufacture, original labeler (unverified), or unknown. It comes from openFDA's original-packager
   flag and SPL establishment operations. The Orange Book applicant firm gives
   `is_application_holder`.
5. **Recall events.** `int_recall_units` applies protocol steps 1–6 and 8 per recall record and
   product unit (ingredient × family). Records that yield no unit keep one row, so the exclusion
   flowchart can count them. `fct_recall_events` then chains groups (FDA `event_id` × firm ×
   ingredient × family) whose dates are within 180 days of the previous group.
6. **Assertions on every table:**
   - unique keys;
   - not-null keys;
   - accepted values (classification, family, role, link rule, FAERS attribution and variant);
   - date sanity;
   - row consistency rules.

   Custom assertions check:
   - referential integrity of every mart's firm and ingredient keys;
   - that each eligible unit is in exactly one event;
   - that each FAERS manufacturer name resolves to one firm;
   - that SDUD shares sum to 1.

## Consequences
- The first builds' assertions found data facts, which are now handled and documented in
  `docs/data-catalog.md` (Phase 3 models):
  - inspections repeat per product type;
  - a product NDC is listed twice (finished drug and drug for further processing);
  - 49 SDUD rows carry the wrong labeler code;
  - 11,563 SPL entries have no name;
  - one warning letter was posted 24 days before its issue date;
  - RxNorm maps 94 two-ingredient products to one ingredient.
- FAERS has no dosage form. FAERS marts are therefore per firm × ingredient, and S1–S3 cannot
  separate a firm's tablet from its capsule.
- A full rebuild takes about one minute and scans about 2 GB (`stg_sdud_quarterly` is 1.6 GB of
  that), well inside the sandbox's free query allowance.
