// Shared SQL rules for the Switchback models. Each function returns a SQL expression string.
// Kept in one place so staging, intermediate and mart tables apply identical definitions.

// NDC directory dosage form -> protocol dosage-form family (Section 3, step 3).
// Tablet or capsule families are forms whose name begins TABLET or CAPSULE; modified-release
// (extended or delayed release) is kept separate from immediate-release.
function ndcFamily(dosageForm) {
  return `CASE
    WHEN NOT REGEXP_CONTAINS(${dosageForm}, r'^(TABLET|CAPSULE)') THEN NULL
    WHEN REGEXP_CONTAINS(${dosageForm}, r'(EXTENDED|DELAYED) RELEASE')
      THEN CONCAT(REGEXP_EXTRACT(${dosageForm}, r'^(TABLET|CAPSULE)'), '_MR')
    ELSE CONCAT(REGEXP_EXTRACT(${dosageForm}, r'^(TABLET|CAPSULE)'), '_IR')
  END`;
}

// RxNorm dose form or clinical drug name -> the same families. Sublingual, buccal and vaginal
// tablets are not oral solids.
function rxnormFamily(text) {
  return `CASE
    WHEN ${text} IS NULL OR NOT REGEXP_CONTAINS(${text}, r'\\b(Tablet|Capsule)')
      OR REGEXP_CONTAINS(${text}, r'\\b(Sublingual|Buccal|Vaginal)\\b') THEN NULL
    WHEN REGEXP_CONTAINS(${text}, r'(Extended|Delayed) Release')
      THEN CONCAT(UPPER(REGEXP_EXTRACT(${text}, r'\\b(Tablet|Capsule)')), '_MR')
    ELSE CONCAT(UPPER(REGEXP_EXTRACT(${text}, r'\\b(Tablet|Capsule)')), '_IR')
  END`;
}

// Hyphenated 10-digit package NDC (4-4-2, 5-3-2, 5-4-1) or 5-4-2 -> 11 digits; 11 bare digits
// pass through; anything else (product-level NDCs, malformed text) -> NULL.
// Mirrors switchback.ingest.sources.rxnorm.normalize_ndc11.
function ndc11(ndc) {
  const x = `TRIM(${ndc})`;
  return `CASE
    WHEN REGEXP_CONTAINS(${x}, r'^\\d{11}$') THEN ${x}
    WHEN REGEXP_CONTAINS(${x}, r'^(\\d{4}-\\d{4}-\\d{2}|\\d{5}-\\d{3}-\\d{2}|\\d{5}-\\d{4}-\\d{1,2})$')
      THEN CONCAT(LPAD(SPLIT(${x}, '-')[OFFSET(0)], 5, '0'),
                  LPAD(SPLIT(${x}, '-')[OFFSET(1)], 4, '0'),
                  LPAD(SPLIT(${x}, '-')[OFFSET(2)], 2, '0'))
  END`;
}

// Product NDC (labeler-product, as the NDC directory writes it) from a hyphenated NDC.
function productNdc(ndc) {
  const x = `TRIM(${ndc})`;
  return `CASE
    WHEN REGEXP_CONTAINS(${x}, r'^\\d{4,5}-\\d{3,4}(-\\d{1,2})?$')
      THEN CONCAT(SPLIT(${x}, '-')[OFFSET(0)], '-', SPLIT(${x}, '-')[OFFSET(1)])
  END`;
}

// Quarter index (year * 4 + quarter - 1) so "the 4 quarters before" is simple arithmetic.
function quarterIndex(year, quarter) {
  return `(${year} * 4 + ${quarter} - 1)`;
}

module.exports = { ndcFamily, rxnormFamily, ndc11, productNdc, quarterIndex };
