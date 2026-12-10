// RxNorm dose form (TTY=DF) -> protocol dosage-form family (D-017, R-017.1).
// Documented, with reasons, in docs/rxnorm-dose-form-families.md; tests/unit/test_dose_form_mapping.py
// checks that this table and the document match exactly. Every RxNorm dose form not listed here
// is not an oral tablet or capsule (family NULL). Listed with family null: forms that look like a
// tablet but are not oral solids in the protocol's sense.
const DOSE_FORM_FAMILY = {
  "Oral Tablet": "TABLET_IR",
  "Chewable Tablet": "TABLET_IR",
  "Disintegrating Oral Tablet": "TABLET_IR",
  "Effervescent Oral Tablet": "TABLET_IR",
  "Tablet for Oral Suspension": "TABLET_IR",
  "Extended Release Oral Tablet": "TABLET_MR",
  "Delayed Release Oral Tablet": "TABLET_MR",
  "Chewable Extended Release Oral Tablet": "TABLET_MR",
  "Oral Capsule": "CAPSULE_IR",
  "Extended Release Oral Capsule": "CAPSULE_MR",
  "Delayed Release Oral Capsule": "CAPSULE_MR",
  "Sublingual Tablet": null,
  "Buccal Tablet": null,
  "Sustained Release Buccal Tablet": null,
  "Oral Lozenge": null,
  "Oral Pellet": null,
  "Oral Wafer": null,
};

// Longest names first, so a suffix match on a clinical drug name finds the full dose form.
const BY_LENGTH = Object.keys(DOSE_FORM_FAMILY).sort((a, b) => b.length - a.length);

function literal(value) {
  return value === null ? "CAST(NULL AS STRING)" : `'${value}'`;
}

// Family of an exact RxNorm dose form name.
function familyOfDoseForm(expr) {
  const cases = BY_LENGTH.map((name) => `WHEN '${name}' THEN ${literal(DOSE_FORM_FAMILY[name])}`);
  return `(CASE ${expr} ${cases.join(" ")} ELSE CAST(NULL AS STRING) END)`;
}

// Dose form at the end of an RxNorm clinical or branded drug name ("... 500 MG Oral Tablet
// [Brand]"), or NULL.
function doseFormOfName(expr) {
  const base = `REGEXP_REPLACE(${expr}, r'\\s*\\[[^\\]]*\\]\\s*$', '')`;
  const cases = BY_LENGTH.map((name) => `WHEN ENDS_WITH(${base}, ' ${name}') THEN '${name}'`);
  return `(CASE ${cases.join(" ")} ELSE CAST(NULL AS STRING) END)`;
}

module.exports = { DOSE_FORM_FAMILY, familyOfDoseForm, doseFormOfName };
