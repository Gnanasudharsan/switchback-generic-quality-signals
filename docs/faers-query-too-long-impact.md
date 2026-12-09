# FAERS series the API cannot answer: impact on pre-registered events (D-011)

Prepared 2026-12-09, **before any FAERS count was examined**. It uses only query lengths, the
fetch scope, and public recall records. No adverse-event count, signal or outcome was looked at.
Recall records are public FDA enforcement reports, linked below. A recall listed here is a fact
about a regulatory record. It is not a finding about product quality.

## Which series fail

openFDA rejects request URLs longer than 8,192 bytes (HTTP 414). Every one of the 699 rejected
requests logged so far is longer than that, and every answered query is shorter (the longest
cached answer is 7,839 bytes). Applying that limit to all 52,166 planned series:

| Ingredient (RxCUI) | Manufacturers | Unique series rejected | Variants rejected | Signals affected |
|---|---|---|---|---|
| ibuprofen (5640) | 247 | 1,482 of 1,482 | all six | S1, S2, S3, S3b and SA7 (all FAERS signals) |
| acetaminophen (161) | 233 | 699 of 1,398 | `quality`, `quality_serious`, `quality_consumer` | S2 (needs `quality`) and its SA7 variants; S1, S3, S3b are answerable |

Ingredient-level series (`ingredient_all`, `ingredient_quality`) are short and are answered for
both. These are what SA3 uses. No other ingredient is affected; the next longest (diphenhydramine)
peaks at 7,384 bytes.

## Events and controls affected

Controls are other firms with the same ingredient (protocol Section 4), so **every control of an
affected event is affected in the same way**.

Below are the recall records that pass protocol Section 3 steps 1 (Class I/II drug recall,
initiated 2014–2024), 3–4 (single-ingredient tablet or capsule, from the RxNorm scope decision)
and 5 (not labeling-only), for the two ingredients. Steps 2 (ANDA), 6 (multisource), 7 (event
grouping) and 8 (firm resolution) run in Phase 3, so this list is an **upper bound**.
Five acetaminophen records carry OTC monograph number M013 rather than an ANDA, so step 2 will
exclude them.

36 records, 19 FDA `event_id`s (acetaminophen: 10 records, 9 event ids; ibuprofen: 26 records,
10 event ids).

| Ingredient | Recall | FDA event | Class | Initiated | Recalling firm | Application (openFDA) | Reason category |
|---|---|---|---|---|---|---|---|
| acetaminophen | [D-0858-2020](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-0858-2020") | 84857 | Class II | 2020-02-03 | Contract Pharmacal Corporation | M013 | contamination |
| acetaminophen | [D-1005-2020](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-1005-2020") | 85158 | Class II | 2020-03-06 | H J Harkins Company Inc dba Pharma Pac | unresolved (Phase 3: NDC lookup) | contamination |
| acetaminophen | [D-0358-2021](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-0358-2021") | 87436 | Class I | 2021-03-02 | A-S Medication Solutions LLC. | M013 | mix-up / wrong product |
| acetaminophen | [D-0497-2021](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-0497-2021") | 87512 | Class II | 2021-03-15 | Cardinal Health Inc. | unresolved (Phase 3: NDC lookup) | CGMP / manufacturing |
| acetaminophen | [D-0729-2021](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-0729-2021") | 88322 | Class II | 2021-06-16 | Spirit Pharmaceuticals | unresolved (Phase 3: NDC lookup) | physical defect |
| acetaminophen | [D-0467-2022](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-0467-2022") | 89464 | Class II | 2022-01-24 | Ultra Seal Corporation | unresolved (Phase 3: NDC lookup) | CGMP / manufacturing |
| acetaminophen | [D-0491-2022](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-0491-2022") | 89464 | Class II | 2022-01-24 | Ultra Seal Corporation | unresolved (Phase 3: NDC lookup) | CGMP / manufacturing |
| acetaminophen | [D-0765-2023](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-0765-2023") | 92380 | Class II | 2023-05-22 | Aurobindo Pharma USA Inc. | M013 | other impurity / degradant |
| acetaminophen | [D-0566-2024](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-0566-2024") | 94675 | Class II | 2024-05-20 | Contract Pharmacal Corporation | M013 | physical defect |
| acetaminophen | [D-0631-2024](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-0631-2024") | 94873 | Class I | 2024-06-21 | A-S Medication Solutions LLC | M013 | mix-up / wrong product |
| ibuprofen | [D-1589-2014](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-1589-2014") | 68779 | Class I | 2014-07-01 | American Health Packaging | unresolved (Phase 3: NDC lookup) | mix-up / wrong product |
| ibuprofen | [D-1055-2017](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-1055-2017") | 77576 | Class II | 2017-06-16 | Time-Cap Laboratories, Inc. | ANDA090796 | contamination |
| ibuprofen | [D-0239-2018](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-0239-2018") | 78822 | Class II | 2018-01-09 | Marksans Pharma Inc. | unresolved (Phase 3: NDC lookup) | physical defect |
| ibuprofen | [D-0240-2018](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-0240-2018") | 78822 | Class II | 2018-01-09 | Marksans Pharma Inc. | unresolved (Phase 3: NDC lookup) | physical defect |
| ibuprofen | [D-0238-2018](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-0238-2018") | 78822 | Class II | 2018-01-09 | Marksans Pharma Inc. | unresolved (Phase 3: NDC lookup) | physical defect |
| ibuprofen | [D-0237-2018](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-0237-2018") | 78822 | Class II | 2018-01-09 | Marksans Pharma Inc. | ANDA091239 | physical defect |
| ibuprofen | [D-0235-2018](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-0235-2018") | 78822 | Class II | 2018-01-09 | Marksans Pharma Inc. | ANDA091239 | physical defect |
| ibuprofen | [D-0583-2018](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-0583-2018") | 79361 | Class II | 2018-01-10 | Spirit Pharmaceuticals, LLC | ANDA091239 | CGMP / manufacturing |
| ibuprofen | [D-0690-2018](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-0690-2018") | 79349 | Class II | 2018-01-11 | Time-Cap Laboratories, Inc. | unresolved (Phase 3: NDC lookup) | physical defect |
| ibuprofen | [D-0688-2018](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-0688-2018") | 79349 | Class II | 2018-01-11 | Time-Cap Laboratories, Inc. | unresolved (Phase 3: NDC lookup) | physical defect |
| ibuprofen | [D-0693-2018](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-0693-2018") | 79349 | Class II | 2018-01-11 | Time-Cap Laboratories, Inc. | unresolved (Phase 3: NDC lookup) | physical defect |
| ibuprofen | [D-0691-2018](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-0691-2018") | 79349 | Class II | 2018-01-11 | Time-Cap Laboratories, Inc. | unresolved (Phase 3: NDC lookup) | physical defect |
| ibuprofen | [D-0687-2018](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-0687-2018") | 79349 | Class II | 2018-01-11 | Time-Cap Laboratories, Inc. | ANDA090796 | physical defect |
| ibuprofen | [D-0695-2018](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-0695-2018") | 79349 | Class II | 2018-01-11 | Time-Cap Laboratories, Inc. | ANDA075010 | physical defect |
| ibuprofen | [D-0686-2018](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-0686-2018") | 79349 | Class II | 2018-01-11 | Time-Cap Laboratories, Inc. | ANDA075010 | physical defect |
| ibuprofen | [D-0689-2018](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-0689-2018") | 79349 | Class II | 2018-01-11 | Time-Cap Laboratories, Inc. | ANDA090796 | physical defect |
| ibuprofen | [D-0685-2018](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-0685-2018") | 79349 | Class II | 2018-01-11 | Time-Cap Laboratories, Inc. | ANDA091239 | physical defect |
| ibuprofen | [D-0694-2018](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-0694-2018") | 79349 | Class II | 2018-01-11 | Time-Cap Laboratories, Inc. | ANDA091239 | physical defect |
| ibuprofen | [D-0692-2018](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-0692-2018") | 79349 | Class II | 2018-01-11 | Time-Cap Laboratories, Inc. | ANDA090796 | physical defect |
| ibuprofen | [D-0341-2018](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-0341-2018") | 79023 | Class II | 2018-01-25 | PD-Rx Pharmaceuticals, Inc. | unresolved (Phase 3: NDC lookup) | CGMP / manufacturing |
| ibuprofen | [D-1055-2022](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-1055-2022") | 89646 | Class II | 2022-04-13 | Mckesson Medical-Surgical Inc. Corporate Office | ANDA075682 | CGMP / manufacturing |
| ibuprofen | [D-0646-2024](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-0646-2024") | 95098 | Class II | 2024-08-06 | Dr. Reddy's Laboratories, Inc. | ANDA075682 | other impurity / degradant |
| ibuprofen | [D-0644-2024](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-0644-2024") | 95098 | Class II | 2024-08-06 | Dr. Reddy's Laboratories, Inc. | ANDA075682 | other impurity / degradant |
| ibuprofen | [D-0645-2024](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-0645-2024") | 95098 | Class II | 2024-08-06 | Dr. Reddy's Laboratories, Inc. | ANDA075682 | other impurity / degradant |
| ibuprofen | [D-0647-2024](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-0647-2024") | 95132 | Class II | 2024-08-08 | Preferred Pharmaceuticals, Inc. | unresolved (Phase 3: NDC lookup) | other impurity / degradant |
| ibuprofen | [D-0041-2025](https://api.fda.gov/drug/enforcement.json?search=recall_number:"D-0041-2025") | 95618 | Class II | 2024-08-09 | Direct Rx | unresolved (Phase 3: NDC lookup) | other impurity / degradant |

## What happens to them

D-012 computes these series from openFDA's bulk files. If its validation passes, the affected
events are analyzed like all others. If it fails, the series stay `query_too_long` (not
computable), and Phase 5 reports the primary results **with and without** these events and
their controls. Phase 5 reports the with/without comparison in either case, so the change of
method is visible.
