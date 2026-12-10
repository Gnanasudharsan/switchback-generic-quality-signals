-- D-013 quarantine (2026-12-10). The first openfda_faers_bulk load matched reaction terms
-- case-sensitively, so every series with a QUALITY clause (variants quality, quality_serious,
-- quality_consumer) was undercounted. Those rows are moved to *_stale_pre_d013 tables and
-- removed from the live tables, so nothing downstream can read them by accident.
-- Sandbox rules: CREATE OR REPLACE only (no UPDATE/DELETE/MERGE).
-- The D-013 rerun replaces faers_bulk_series and faers_bulk_daily in full.

CREATE OR REPLACE TABLE raw_openfda.faers_bulk_series_stale_pre_d013
OPTIONS (description = "STALE, DO NOT USE (D-013): quality-variant bulk FAERS series undercounted by case-sensitive reaction matching. Kept only as the record of the bug.")
AS SELECT *, 'D-013 case-sensitive reaction terms' AS stale_reason
FROM raw_openfda.faers_bulk_series
WHERE variant IN ('quality', 'quality_serious', 'quality_consumer');

CREATE OR REPLACE TABLE raw_openfda.faers_bulk_daily_stale_pre_d013
OPTIONS (description = "STALE, DO NOT USE (D-013): daily counts of the quarantined quality-variant series.")
AS SELECT d.*, 'D-013 case-sensitive reaction terms' AS stale_reason
FROM raw_openfda.faers_bulk_daily AS d
WHERE d.series_id IN (SELECT series_id FROM raw_openfda.faers_bulk_series_stale_pre_d013);

CREATE OR REPLACE TABLE raw_openfda.faers_bulk_daily
PARTITION BY RANGE_BUCKET(receive_year, GENERATE_ARRAY(2004, 2027, 1))
CLUSTER BY ingredient_rxcui, series_id
OPTIONS (description = "Bulk FAERS daily counts. Quality-variant series quarantined pending the D-013 rerun.")
AS SELECT * FROM raw_openfda.faers_bulk_daily
WHERE series_id NOT IN (SELECT series_id FROM raw_openfda.faers_bulk_series_stale_pre_d013);

CREATE OR REPLACE TABLE raw_openfda.faers_bulk_series
OPTIONS (description = "Bulk FAERS series. Quality-variant series quarantined pending the D-013 rerun.")
AS SELECT * FROM raw_openfda.faers_bulk_series
WHERE variant NOT IN ('quality', 'quality_serious', 'quality_consumer');
