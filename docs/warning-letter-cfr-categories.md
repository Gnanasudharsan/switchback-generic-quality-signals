# 21 CFR sections → warning-letter categories (Phase 4 ground truth)

This table is the ground truth for evaluating the warning-letter extractor. It was committed
**before any language-model output was compared with it**. The code copy is `CATEGORY_MAP` in
`switchback/extract/cfr.py`; `tests/unit/test_extract_cfr.py` fails if the two differ.

## Categories

| Category | Meaning |
|---|---|
| `data_integrity` | Records, laboratory and batch data, computer-system controls, audit trails |
| `contamination_sterility` | Microbial or cross-contamination, aseptic processing, facilities, environmental monitoring |
| `testing_specifications` | Testing of components, in-process and finished product; specifications; stability |
| `equipment_cleaning` | Equipment design, maintenance, calibration, cleaning |
| `process_validation` | Written production procedures, process validation and control, deviations |
| `quality_unit_oversight` | Quality unit authority and responsibilities, investigations, record review |
| `other` | Anything else: packaging and labeling, holding and distribution, and every section outside Part 211 (210 general, 212 PET, 111 dietary supplements, 201 labeling, 207 registration, 310/314/330 approval and monographs, 820 devices, …) |

## Which citations count

A letter lists each charge as a numbered statement ending with its citation in parentheses, for
example `(21 CFR 211.192)`. Only those **charge citations** (a `21 CFR` reference directly after
`(`, `[`, `(see` or `(see also`, and the rest of its list) are ground truth. Footnotes of the form
`See also 21 CFR …` in API letters (charged under ICH Q7, not Part 211) and phrases such as
`(as required under 21 CFR 211.22)` are not charges. Other citations are boilerplate: almost every letter recommends a
consultant "as set forth in 21 CFR 211.34", and `21 CFR parts 210 and 211` restates the general
requirement. Part-level references have no section and are skipped. Lists such as
`211.84(d)(1) and (2)` or `211.137 and 211.166` are expanded.

A letter's ground-truth categories are the categories of all its charge citations. Letters with
no charge citation (for example API letters that cite only section 501(a)(2)(B) of the FD&C Act)
have no ground truth and are left out of the evaluation, and counted.

## Lookup and ambiguity

The most specific key wins: `211.68(b)` before `211.68`. A key with an **alternative** is
ambiguous: a reasonable reader could place the cited problem in either category. In the
evaluation, per letter:

- a **missed** category counts as an ambiguity disagreement, not an error, when every charge
  citation supporting it is ambiguous;
- an **extra** predicted category counts as an ambiguity disagreement, not an error, when it is
  the alternative of an ambiguous charge citation in that letter.

Ambiguity disagreements are reported separately and are not counted in precision or recall.

## Mapping (Part 211)

| Key | Subject | Category | Alternative (ambiguous) |
|---|---|---|---|
| `211.22` | Quality control unit responsibilities | quality_unit_oversight |  |
| `211.25` | Personnel qualifications, training | quality_unit_oversight | other |
| `211.28` | Personnel responsibilities, gowning | contamination_sterility | other |
| `211.34` | Consultants | quality_unit_oversight | other |
| `211.42` | Design and construction | contamination_sterility | equipment_cleaning |
| `211.44` | Lighting | other |  |
| `211.46` | Ventilation, air filtration, heating | contamination_sterility |  |
| `211.48` | Plumbing, potable water | contamination_sterility |  |
| `211.50` | Sewage and refuse | contamination_sterility |  |
| `211.52` | Washing and toilet facilities | contamination_sterility |  |
| `211.56` | Sanitation | contamination_sterility | equipment_cleaning |
| `211.58` | Building maintenance | equipment_cleaning | contamination_sterility |
| `211.63` | Equipment design, size and location | equipment_cleaning |  |
| `211.65` | Equipment construction | equipment_cleaning |  |
| `211.67` | Equipment cleaning and maintenance | equipment_cleaning | contamination_sterility |
| `211.68` | Automatic, mechanical and electronic equipment | data_integrity | equipment_cleaning |
| `211.68(a)` | Calibration and checking of automatic equipment | equipment_cleaning | data_integrity |
| `211.68(b)` | Computer and related system controls | data_integrity |  |
| `211.72` | Filters | contamination_sterility |  |
| `211.80` | Components: general requirements | testing_specifications |  |
| `211.82` | Receipt and storage of components | testing_specifications |  |
| `211.84` | Testing and approval of components | testing_specifications |  |
| `211.86` | Use of approved components | testing_specifications |  |
| `211.87` | Retesting of approved components | testing_specifications |  |
| `211.89` | Rejected components | testing_specifications |  |
| `211.94` | Drug product containers and closures | testing_specifications | contamination_sterility |
| `211.100` | Written procedures; deviations | process_validation |  |
| `211.101` | Charge-in of components | process_validation | testing_specifications |
| `211.103` | Calculation of yield | process_validation |  |
| `211.105` | Equipment identification | equipment_cleaning |  |
| `211.110` | Sampling and testing of in-process materials | process_validation | testing_specifications |
| `211.111` | Time limitations on production | process_validation |  |
| `211.113` | Control of microbiological contamination | contamination_sterility |  |
| `211.115` | Reprocessing | process_validation |  |
| `211.122` | Materials examination and usage criteria | other |  |
| `211.125` | Labeling issuance | other |  |
| `211.130` | Packaging and labeling operations | other |  |
| `211.132` | Tamper-evident packaging | other |  |
| `211.134` | Drug product inspection | other |  |
| `211.137` | Expiration dating | testing_specifications | other |
| `211.142` | Warehousing procedures | other |  |
| `211.150` | Distribution procedures | other |  |
| `211.160` | Laboratory controls: general | testing_specifications |  |
| `211.165` | Testing and release for distribution | testing_specifications |  |
| `211.166` | Stability testing | testing_specifications |  |
| `211.167` | Special testing requirements (sterility, pyrogens) | contamination_sterility | testing_specifications |
| `211.170` | Reserve samples | testing_specifications |  |
| `211.173` | Laboratory animals | testing_specifications |  |
| `211.176` | Penicillin contamination | contamination_sterility |  |
| `211.180` | Records: general requirements | data_integrity |  |
| `211.182` | Equipment cleaning and use log | equipment_cleaning | data_integrity |
| `211.184` | Component, container and labeling records | data_integrity | testing_specifications |
| `211.186` | Master production records | process_validation | data_integrity |
| `211.188` | Batch production records | data_integrity | process_validation |
| `211.192` | Production record review, investigations | quality_unit_oversight |  |
| `211.194` | Laboratory records | data_integrity | testing_specifications |
| `211.196` | Distribution records | other |  |
| `211.198` | Complaint files | quality_unit_oversight | other |
| `211.204` | Returned drug products | other |  |
| `211.208` | Drug product salvaging | other |  |

Every key not listed maps to `other`.
