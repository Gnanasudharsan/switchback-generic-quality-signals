# Looker Studio public report: click-steps (owner action)

A public Looker Studio report on **factual public FDA records only**. It uses the Phase 3
public-data marts; no synthetic member data, no behavioral score, no FAERS counts by firm and no
ranking of firms. Every row links to its FDA source.

Time: about 15 minutes. Cost: $0 (Looker Studio is free; one extract reads about 10 MB from the
BigQuery sandbox).

## What to connect

| Item | Value |
|---|---|
| Google account | The one that owns the BigQuery sandbox project |
| BigQuery project | `switchback-sbx-12012012` (also `GCP_PROJECT_ID` in `~/.switchback/keys.env`) |
| Dataset | `sb_marts` (public-data marts) |
| Tables | `mart_regulatory_timeline` (67,968 rows: recalls, warning letters, import alerts, inspection classifications; every row has `source_url`) and `dim_firm` (firm names only) |
| Not used | `raw_*`, `sb_staging`, `sb_intermediate`, `sb_backtest`; `fct_faers_weekly_by_firm_product` and `fct_sdud_quarterly_share` (counts by firm that could be read as a score). No synthetic data is in BigQuery at all: the Phase 6–7 synthetic data never leaves the local machine. |

## Live connection or "Extract data"?

**Use Extract data**, with automatic updates **off**, refreshed by hand after each rebuild.

- **The report keeps working when sandbox tables expire.** An extract is a snapshot stored in
  Looker Studio. A live BigQuery source fails as soon as `sb_marts` expires (next on 2027-02-10;
  the `raw_*` inputs expire from 2027-02-07). The report would show errors until a rebuild.
- **It costs no sandbox query quota per viewer.** A live source runs a query for viewers whenever
  the cache is cold.
- **It is a dated snapshot.** That fits a factual record: the report states its extract date, like
  every results file in the repo.
- **Automatic updates stay off** because a scheduled update that runs while the tables have expired
  would fail. Refreshing by hand after a successful rebuild avoids that.
- **Size:** the extract (6 fields × 67,968 rows) is well under Looker Studio's 100 MB extract
  limit.

## 1. Create the BigQuery source (used only to feed the extract)

1. Open <https://lookerstudio.google.com>, signed in with the account that owns the project.
2. **Create** (top left) → **Data source** → **BigQuery**. Authorize if asked.
3. Left column: **CUSTOM QUERY** → choose `switchback-sbx-12012012` as the billing project.
4. Paste:

   ```sql
   SELECT
     t.action_type,
     t.action_date,
     t.detail,
     t.category,
     t.source_url,
     f.firm_name
   FROM `switchback-sbx-12012012.sb_marts.mart_regulatory_timeline` AS t
   JOIN `switchback-sbx-12012012.sb_marts.dim_firm` AS f USING (firm_id)
   ```

   Every timeline row has a firm in `dim_firm` (checked: 67,968 of 67,968), so the join drops
   nothing.
5. Leave **Use Legacy SQL** off → **Connect**.
6. On the fields screen, set `source_url` to **Type → URL** and check that `action_date` is
   **Date**. Name the source `Switchback — BigQuery (feeds extract)` → close it. Do **not** create
   a report from it.

## 2. Create the extract (the report's only data source)

1. **Create** → **Data source** → search for and choose **Extract Data**.
2. Select the source `Switchback — BigQuery (feeds extract)`.
3. Add every field as a dimension: `action_type`, `action_date`, `detail`, `category`,
   `source_url`, `firm_name`. Add the metric **Record Count**.
4. **Auto update**: off.
5. **Save and extract**. Name it `Switchback — public FDA actions (extract)`.
6. Check the **Data credentials** in the top bar: **Owner's credentials**, so viewers need no
   BigQuery access.
7. **Create report** → **Add to report**.

## 3. Build the report (4 charts)

Rename the report `Switchback — public FDA actions (factual records)`. Use **Theme and layout →
Simple**.

**Header text box** (Insert → Text), exactly:

> Public FDA records: recalls, warning letters, import alerts (66-40, 99-32) and inspection
> classifications, each linked to its FDA source. A record is a fact about that action only. Signals
> are for review, not evidence of a quality defect. Not medical advice. Data extracted
> YYYY-MM-DD from the Switchback marts (github.com/Gnanasudharsan/switchback-generic-quality-signals).

Replace `YYYY-MM-DD` with the extract date.

**Controls** (top row): **Drop-down list** on `action_type`, **Drop-down list** on `firm_name`
(search on), **Date range control** (default: auto).

**Chart 1: Scorecards, one per action type.** Insert → **Scorecard**, 4 times. Each has metric
**Record Count** and a filter (Setup → Filter → Add a filter) `action_type` equal to `recall`,
`warning_letter`, `import_alert` or `inspection` in turn. Labels: Recalls, Warning letters, Import
alert entries, Inspections.

**Chart 2: Actions over time.** Insert → **Time series chart**.
- Dimension: `action_date`, type **Year** (Year Quarter if you prefer more detail).
- Breakdown dimension: `action_type`.
- Metric: **Record Count**.
- Title: `FDA actions per year, by type`.
- Note: warning letters in the marts start in 2021, so the series starts there.

**Chart 3: Recalls by reason and class.** Insert → **Bar chart** (horizontal, stacked).
- Dimension: `category` (recall reason group).
- Breakdown dimension: `detail` (Class I, II, III).
- Metric: **Record Count**, sorted descending.
- Filter: `action_type` equal to `recall`.
- Title: `Recalls by reason group and class`.

**Chart 4: Records table with FDA links.** Insert → **Table**.
- Dimensions: `action_date`, `firm_name`, `action_type`, `detail`, `category`, `source_url`.
- Metric: **Record Count**. Sort by `action_date`, descending; 25 rows per page.
- `source_url` shows as a link because its type is URL.
- Title: `Records (each links to its FDA source)`.

## 4. Share publicly

1. **Share** → **Manage access** → **Link settings: Anyone with the link can view** → **Save**.
2. **Copy link** and send it back. It will be added to the README, the site's Methods & data page
   and `docs/requests.md`.

## Refresh

After a rebuild (`docs/runbook.md`, "Looker Studio report refresh"):

1. Open the extract data source → **Edit connection** → **Save and extract**.
2. Update the extract date in the header text box.

The labels above are the Looker Studio names as of December 2026. If a button has moved, the steps
are the same.
