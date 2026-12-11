// Referential integrity: every firm, ingredient and product key used by a mart exists in its
// dimension. Each assertion returns the offending rows; Dataform fails the run if any exist.
const checks = [
  ["dim_product", "firm_id", "dim_firm", "firm_id"],
  ["fct_recall_events", "firm_id", "dim_firm", "firm_id"],
  ["fct_recall_events_sensitivity", "firm_id", "dim_firm", "firm_id"],
  ["fct_warning_letters", "firm_id", "dim_firm", "firm_id"],
  ["fct_import_alerts", "firm_id", "dim_firm", "firm_id"],
  ["fct_inspections", "firm_id", "dim_firm", "firm_id"],
  ["fct_faers_weekly_by_firm_product", "firm_id", "dim_firm", "firm_id"],
  ["fct_sdud_quarterly_share", "firm_id", "dim_firm", "firm_id"],
  ["mart_regulatory_timeline", "firm_id", "dim_firm", "firm_id"],
  ["fct_recall_events", "ingredient_rxcui", "stg_scope_ingredients", "ingredient_rxcui"],
  ["fct_recall_events_sensitivity", "ingredient_rxcui", "stg_scope_ingredients", "ingredient_rxcui"],
  ["fct_faers_weekly_by_firm_product", "ingredient_rxcui", "stg_scope_ingredients", "ingredient_rxcui"],
  ["fct_sdud_quarterly_share", "ingredient_rxcui", "stg_scope_ingredients", "ingredient_rxcui"],
];
for (const [table, column, parent, key] of checks) {
  assert(`ref_${table}_${column}`, {
    schema: "sb_assertions",
    tags: ["models"],
    description: `${table}.${column} exists in ${parent}.${key}`,
  }).query((ctx) => `
    SELECT c.${column}
    FROM ${ctx.ref(table)} AS c
    LEFT JOIN ${ctx.ref(parent)} AS p ON p.${key} = c.${column}
    WHERE c.${column} IS NOT NULL AND p.${key} IS NULL`);
}

// Every eligible unit lands in exactly one event, for the primary and the sensitivity set.
for (const [name, table, flag] of [["recall_units_in_one_event", "fct_recall_events", "eligible"],
                                   ["recall_units_in_one_event_sensitivity", "fct_recall_events_sensitivity", "eligible_sensitivity"]]) {
  assert(name, {
    schema: "sb_assertions",
    tags: ["models"],
    description: `Each unit with ${flag} belongs to exactly one row of ${table}`,
  }).query((ctx) => `
    WITH unit_events AS (
      SELECT u.unit_key, COUNT(e.event_key) AS n_events
      FROM ${ctx.ref("int_recall_units")} AS u
      LEFT JOIN ${ctx.ref(table)} AS e
        ON e.firm_id = u.firm_id AND e.ingredient_rxcui = u.ingredient_rxcui
        AND e.dose_form_family = u.dose_form_family AND u.recall_number IN UNNEST(e.recall_numbers)
      WHERE u.${flag}
      GROUP BY 1
    )
    SELECT * FROM unit_events WHERE n_events != 1`);
}

// A FAERS manufacturer name resolves to one firm (the attribution rule needs a single firm).
assert("faers_name_single_firm", {
  schema: "sb_assertions",
  tags: ["models"],
  description: "Each FAERS manufacturer name resolves to exactly one firm",
}).query((ctx) => `
  SELECT raw_name, COUNT(DISTINCT firm_id) AS n_firms
  FROM ${ctx.ref("stg_firm_mentions")}
  WHERE source = 'faers_manufacturer'
  GROUP BY 1
  HAVING n_firms != 1`);

// Market shares add up to 1 in every market with reported units.
assert("sdud_shares_sum_to_one", {
  schema: "sb_assertions",
  tags: ["models"],
  description: "SDUD shares sum to 1 per ingredient, family and quarter",
}).query((ctx) => `
  SELECT ingredient_rxcui, family, year, quarter, SUM(share) AS total
  FROM ${ctx.ref("fct_sdud_quarterly_share")}
  WHERE market_units > 0
  GROUP BY 1, 2, 3, 4
  HAVING ABS(total - 1) > 1e-6`);

// Phase 4: every extracted letter is a known warning letter with fetched text.
assert("letter_extractions_known_letters", {
  schema: "sb_assertions",
  tags: ["extract"],
  description: "Every extraction's letter_url is in stg_warning_letters with text",
}).query((ctx) => `
  SELECT e.letter_url
  FROM ${ctx.ref("stg_letter_extractions")} AS e
  LEFT JOIN ${ctx.ref("stg_warning_letters")} AS w USING (letter_url)
  WHERE w.letter_url IS NULL OR NOT w.has_text
`);
