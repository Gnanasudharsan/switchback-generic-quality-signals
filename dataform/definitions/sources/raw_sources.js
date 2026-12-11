// Phase 2 raw tables (loaded by `switchback ingest` and `switchback resolve-firms`).
// Declarations only: Dataform never writes to raw datasets.
const raw = {
  raw_openfda: ["enforcement", "ndc_products", "ndc_packages", "faers_series", "faers_daily",
                "faers_bulk_series", "faers_bulk_daily", "faers_firm_series", "faers_firm_daily"],
  raw_fda: ["products", "listing", "letter_text", "red_list", "inspections",
            "letter_extractions", "letter_cfr_truth"],
  raw_nlm: ["concepts", "ingredient_ndcs", "ndc_status", "scope_ingredients", "ndc_properties"],
  raw_medicaid: ["utilization"],
  raw_labels: ["spl_establishments", "openfda_labels"],
  raw_identity: ["firms", "firm_mentions", "record_firms"],
};
for (const [schema, tables] of Object.entries(raw)) {
  for (const name of tables) {
    declare({ schema, name });
  }
}
