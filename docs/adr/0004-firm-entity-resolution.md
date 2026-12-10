# ADR 0004: Firm entity resolution: identifiers first, transparent name rules, held-out evaluation

- Status: accepted
- Date: 2026-12-10
- Evidence: [`results/entity_resolution.json`](../../results/entity_resolution.json),
  `switchback/identity/`, `tests/unit/test_identity_*.py`

## Context
Signal S5 and FAERS attribution need one firm entity per company across eight sources. Each
source names firms in its own way, and only some carry identifiers:

| Source | Name | Identifier |
|---|---|---|
| NDC directory | `labeler_name` | labeler code |
| FAERS (`openfda.manufacturer_name`) | manufacturer name | labeler codes of NDC products with that name |
| SPL (DailyMed) | labeler, registrant, establishment | DUNS |
| Inspections | legal name | FEI |
| Warning letters | company name | FEI, when the letter text cites exactly one |
| Recalls, import alerts, Orange Book | firm or applicant name | none |

Identifiers alone are not enough. Recalls, import alerts and the Orange Book carry none, and a
company has many FEIs (sites) and labeler codes. Names alone are risky: different companies have
similar names ("A & S" vs "A & Z"), and some sources put a drug name in the firm field.

## Decision
1. **Mentions.** A mention is each distinct (source, raw name, identifier) combination
   (`mentions.py`). The record keys behind each mention are written to `raw_identity.record_firms`,
   so the models join records to firms without repeating any matching logic in SQL.
2. **Name normalization** (`names.py`). The steps are:
   - uppercase, `&` → AND, apostrophes removed;
   - punctuation → space;
   - leading THE dropped;
   - trailing legal forms (INC, LLC, LTD, GMBH, PVT, …) dropped repeatedly while more than one token
     remains.

   The compact key also removes spaces.
3. **Link rules, in order.** Union-find (`resolve.py`) applies these rules:
   1. **Junk names never link by name.** A junk name is a key shorter than 3 characters or a key
      equal to a drug or ingredient name from the NDC directory.
   2. **Identifier.** Mentions sharing a labeler code, FEI or DUNS link, but only when the name is
      consistent with the identifier's most common name: same compact key, word subset, or ratio
      ≥ 0.80. This keeps a mistyped DUNS from bridging two companies.
   3. **Exact normalized name**, then **compact name** (spacing differences).
   4. **Fuzzy.** This rule applies only to firms that have no identifier. It is decided per firm,
      not per spelling:
      - the best similarity to each candidate firm must reach the threshold;
      - numbers in the two names must agree;
      - either there is a single candidate, or the best beats the runner-up by a margin of 0.03.
   5. **Ambiguous** matches (several candidates within the margin) stay unlinked.
4. **Evaluation on held-out identifier truth** (`evaluate.py`):
   - **Truth.** Mentions that carry identifiers define true firms (strict truth). A second truth
     also joins identifier groups whose names have the same characters, because one company's sites
     often have different FEIs.
   - **Name-only test.** Name rules are run with identifiers hidden.
   - **Splits.** Units are split into dev and test halves by hash. The fuzzy threshold is chosen by
     F0.5 on dev, from a grid of 0.84–0.97.
   - **Metrics.** Metrics are reported on test only: pairwise and B-cubed precision and recall, with
     cluster-bootstrap 95% intervals (200 replicates, seed 20261208).
5. **Firm id** = `F` + the first 10 hex characters of SHA-256 of the firm's smallest member key. It
   is stable across re-runs for the same data.

## Results (test half, all rules, same-characters truth)
These figures are from `results/entity_resolution.json`.

| Metric | Value | 95% CI |
|---|---|---|
| B-cubed precision | 0.984 | 0.981–0.986 |
| B-cubed recall | 0.967 | 0.955–0.976 |
| Pairwise precision | 0.864 | 0.792–0.935 |
| Pairwise recall | 0.520 | 0.392–0.776 |

Other figures:
- Strict truth gives pairwise precision 0.741 and B-cubed precision 0.953. Most of the false links
  there are the same company at different sites.
- The chosen threshold is 0.95.
- 43,437 mentions resolve to 25,806 firms.
- Link rules used:

  | Rule | Mentions |
  |---|---|
  | identifier | 12,052 |
  | name_exact | 11,352 |
  | name_compact | 113 |
  | fuzzy | 68 |
  | ambiguous (left unlinked) | 5 |
  | none | 19,847 |

## Consequences
- **Low pairwise recall is deliberate.** Name rules do not merge sites whose names differ, such as
  a parent and its subsidiary, or a company before and after an acquisition (e.g. Hemmo →
  Piramal). Acquisitions are not merged. A regulatory action against a subsidiary named
  differently is therefore not attributed to the parent (S5 under-counts, conservatively).
- Precision is favored because a false link would attach another company's regulatory record to
  a firm.
- Recall firms that link to no other source are kept, but they are "not assessable" for S5
  (protocol step 8; 61 of 377 events).
- Changing a rule changes firm ids only for the firms it touches. The evaluation and all metrics
  are rewritten on every run.
