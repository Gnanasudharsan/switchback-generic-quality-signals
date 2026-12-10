# RxNorm dose form → protocol dosage-form family

Used where the current NDC directory does not list an NDC: the recovered recall set (D-017,
R-017.1) and SDUD history. The protocol's families are tablet or capsule × immediate release
(IR) or modified release (MR = extended or delayed release), as defined on NDC directory forms in
protocol Section 3, step 3. This table was committed **before** the family agreement check ran.

The code copy is `dataform/includes/dose_form_families.js`;
`tests/unit/test_dose_form_mapping.py` fails if the two differ.

Source of the dose-form list: RxNav `allconcepts.json?tty=DF` (126 dose forms, 2026-12-10).
Every RxNorm dose form of the scope NDC lists (`raw_nlm.ingredient_ndcs`) and of the recall concepts
(`raw_nlm.concepts`) is one of these 126.

| RxNorm dose form | Family | Reason |
|---|---|---|
| Oral Tablet | TABLET_IR | NDC `TABLET`, `TABLET, FILM COATED`, `TABLET, COATED` |
| Chewable Tablet | TABLET_IR | NDC `TABLET, CHEWABLE` |
| Disintegrating Oral Tablet | TABLET_IR | NDC `TABLET, ORALLY DISINTEGRATING` |
| Effervescent Oral Tablet | TABLET_IR | NDC `TABLET, EFFERVESCENT` |
| Tablet for Oral Suspension | TABLET_IR | NDC `TABLET, FOR SUSPENSION` |
| Extended Release Oral Tablet | TABLET_MR | NDC `TABLET, EXTENDED RELEASE` (incl. film coated, multilayer) |
| Delayed Release Oral Tablet | TABLET_MR | NDC `TABLET, DELAYED RELEASE` |
| Chewable Extended Release Oral Tablet | TABLET_MR | NDC `TABLET, CHEWABLE, EXTENDED RELEASE` |
| Oral Capsule | CAPSULE_IR | NDC `CAPSULE`, `CAPSULE, LIQUID FILLED`, `CAPSULE, GELATIN COATED` |
| Extended Release Oral Capsule | CAPSULE_MR | NDC `CAPSULE, EXTENDED RELEASE` |
| Delayed Release Oral Capsule | CAPSULE_MR | NDC `CAPSULE, DELAYED RELEASE` (incl. pellets) |
| Sublingual Tablet | none | Route sublingual, not oral |
| Buccal Tablet | none | Route buccal, not oral |
| Sustained Release Buccal Tablet | none | Route buccal, not oral |
| Oral Lozenge | none | NDC form `LOZENGE`, not a tablet or capsule family |
| Oral Pellet | none | NDC form `PELLET`, not a tablet or capsule family |
| Oral Wafer | none | NDC form `WAFER`, not a tablet or capsule family |
| (any other dose form) | none | Not an oral tablet or capsule |

**Agreement check (D-017):** at the family level, on 11-digit NDCs present in both the current NDC
directory and an RxNorm NDC source, the directory family (NULL when the directory product is not an
oral tablet or capsule) is compared with this mapping's family. The bar is 98% agreement, reported
separately from the ANDA agreement. A known edge case is expected to disagree: NDC
`TABLET, ORALLY DISINTEGRATING, DELAYED RELEASE` is MR in the directory family.
