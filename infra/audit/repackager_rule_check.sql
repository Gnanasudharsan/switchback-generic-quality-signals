-- R-017.2: check the rule "openFDA harmonized the product but did not mark it original packager
-- => repackager/relabeler" against products whose answer is known independently:
--   original   = the labeler's firm is the Orange Book application holder and no SPL
--                establishment of the labeler's own firm repackages or relabels it;
--   repackager = an SPL establishment of the labeler's own firm repackages or relabels it, that
--                firm does not manufacture it, and it is not the application holder.
WITH own_ops AS (
  SELECT
    p.product_ndc,
    LOGICAL_OR('REPACK' IN UNNEST(e.operations) OR 'RELABEL' IN UNNEST(e.operations)) AS own_repack,
    LOGICAL_OR('MANUFACTURE' IN UNNEST(e.operations)) AS own_manufacture
  FROM sb_marts.dim_product AS p, UNNEST(p.openfda_spl_set_id) AS sid
  JOIN sb_staging.stg_spl_establishments AS e ON e.set_id = sid AND e.role = 'establishment'
  JOIN sb_staging.stg_record_firms AS x
    ON x.source = 'spl' AND x.record_key = e.set_id AND x.raw_name = e.name
  WHERE x.firm_id = p.firm_id
  GROUP BY 1
),
labeled AS (
  SELECT
    p.product_ndc,
    p.labeler_role,
    CASE
      WHEN p.is_application_holder AND NOT COALESCE(o.own_repack, FALSE) THEN 'original'
      WHEN COALESCE(o.own_repack, FALSE) AND NOT COALESCE(o.own_manufacture, FALSE)
        AND NOT COALESCE(p.is_application_holder, FALSE) THEN 'repackager'
    END AS known_answer
  FROM sb_marts.dim_product AS p
  LEFT JOIN own_ops AS o USING (product_ndc)
  WHERE p.labeler_role != 'unknown'
)
SELECT
  IF(labeler_role = 'repackager_relabeler', 'inferred_repackager', 'flagged_original') AS rule_says,
  known_answer,
  COUNT(*) AS products
FROM labeled
WHERE known_answer IS NOT NULL
GROUP BY 1, 2
ORDER BY 1, 2
