// Protocol step 7 (event definition), shared by the primary and sensitivity event tables.
// eligibleColumn: the int_recall_units flag selecting units; recallSet: label stored per row.
function recallEvents(ref, eligibleColumn, recallSet) {
  return `
WITH units AS (
  SELECT * FROM ${ref("int_recall_units")} WHERE ${eligibleColumn}
),
record_groups AS (
  SELECT firm_id, ingredient_rxcui, dose_form_family, fda_event_id,
         MIN(recall_initiation_date) AS group_date
  FROM units
  GROUP BY 1, 2, 3, 4
),
chained AS (
  SELECT
    *,
    IF(DATE_DIFF(group_date, LAG(group_date) OVER product_order, DAY) <= 180, 0, 1) AS starts_event
  FROM record_groups
  WINDOW product_order AS (PARTITION BY firm_id, ingredient_rxcui, dose_form_family
                           ORDER BY group_date, fda_event_id)
),
numbered AS (
  SELECT
    *,
    SUM(starts_event) OVER (PARTITION BY firm_id, ingredient_rxcui, dose_form_family
                            ORDER BY group_date, fda_event_id
                            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS event_seq
  FROM chained
),
events AS (
  SELECT
    u.firm_id,
    u.ingredient_rxcui,
    u.dose_form_family,
    n.event_seq,
    MIN(u.recall_initiation_date) AS t0,
    MAX(u.recall_initiation_date) AS last_initiation_date,
    MIN(u.report_date) AS first_report_date,
    ARRAY_AGG(DISTINCT u.recall_number ORDER BY u.recall_number) AS recall_numbers,
    ARRAY_AGG(DISTINCT u.fda_event_id ORDER BY u.fda_event_id) AS fda_event_ids,
    ARRAY_AGG(DISTINCT u.recalling_firm ORDER BY u.recalling_firm) AS recalling_firm_names,
    ARRAY_AGG(DISTINCT u.source_url ORDER BY u.source_url) AS source_urls,
    IF(LOGICAL_OR(u.classification = 'Class I'), 'Class I', 'Class II') AS most_severe_class,
    ARRAY_AGG(DISTINCT cat IGNORE NULLS ORDER BY cat) AS reason_categories,
    ARRAY_AGG(u.reason_primary_category ORDER BY u.recall_initiation_date, u.recall_number LIMIT 1)[OFFSET(0)]
      AS primary_reason_category,
    ARRAY_CONCAT_AGG(u.labeler_codes) AS labeler_codes_all,
    ARRAY_CONCAT_AGG(u.labeler_firm_keys) AS labeler_firm_keys_all,
    ARRAY_CONCAT_AGG(u.cited_ndcs) AS cited_ndcs_all,
    ANY_VALUE(u.firm_link) AS firm_link,
    LOGICAL_AND(u.s5_assessable) AS s5_assessable,
    MIN(u.n_other_sdud_firms) AS min_other_sdud_firms
  FROM units AS u
  JOIN numbered AS n USING (firm_id, ingredient_rxcui, dose_form_family, fda_event_id)
  LEFT JOIN UNNEST(u.reason_categories) AS cat
  GROUP BY 1, 2, 3, 4
)
SELECT
  '${recallSet}' AS recall_set,
  CONCAT('E', SUBSTR(TO_HEX(SHA256(CONCAT(e.firm_id, '|', e.ingredient_rxcui, '|', e.dose_form_family, '|',
                                          CAST(e.t0 AS STRING)))), 1, 12)) AS event_key,
  e.firm_id,
  f.firm_name,
  e.recalling_firm_names,
  e.firm_link,
  e.s5_assessable,
  e.ingredient_rxcui,
  s.ingredient_name,
  e.dose_form_family,
  e.t0,
  EXTRACT(YEAR FROM e.t0) AS index_year,
  EXTRACT(QUARTER FROM e.t0) AS index_quarter,
  e.last_initiation_date,
  e.first_report_date,
  ARRAY_LENGTH(e.recall_numbers) AS n_records,
  e.recall_numbers,
  e.fda_event_ids,
  e.most_severe_class,
  e.reason_categories,
  e.primary_reason_category,
  ARRAY(SELECT DISTINCT c FROM UNNEST(e.labeler_codes_all) AS c ORDER BY c) AS labeler_codes,
  ARRAY(SELECT DISTINCT k FROM UNNEST(e.labeler_firm_keys_all) AS k ORDER BY k) AS labeler_firm_keys,
  ARRAY(SELECT DISTINCT c FROM UNNEST(e.cited_ndcs_all) AS c ORDER BY c) AS cited_ndcs,
  e.min_other_sdud_firms,
  e.source_urls
FROM events AS e
JOIN ${ref("dim_firm")} AS f USING (firm_id)
LEFT JOIN ${ref("stg_scope_ingredients")} AS s USING (ingredient_rxcui)
`;
}

module.exports = { recallEvents };
