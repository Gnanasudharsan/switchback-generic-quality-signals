# Looker Studio public report: click-steps (owner action)

A Looker Studio report on the **public-record** mart `sb_marts.mart_regulatory_timeline`
(67,968 FDA actions: recalls, warning letters, import alerts, inspections; every row has its FDA
`source_url`) joined to `sb_marts.dim_firm` for firm names. The report shows **factual public
records only**: no behavioral score, no FAERS counts by firm, no ranking of firms.

It takes about 10 minutes. It needs the Google account that owns the BigQuery sandbox project
(`GCP_PROJECT_ID` in `~/.switchback/keys.env`). It costs nothing: Looker Studio is free, and the
queries stay within the sandbox's free monthly query allowance.

## 1. Create the data source

1. Open <https://lookerstudio.google.com> while signed in with the account that owns the sandbox
   project.
2. Click **Create** (top left), then **Data source**.
3. Choose the **BigQuery** connector. Authorize it if asked.
4. In the left column, click **CUSTOM QUERY**, then pick the sandbox project under **Billing
   project**.
5. Paste this query, replacing `PROJECT` with the project ID:

   ```sql
   SELECT
     t.action_type,
     t.action_date,
     t.available_date,
     t.category,
     t.source_url,
     f.firm_name
   FROM `PROJECT.sb_marts.mart_regulatory_timeline` AS t
   LEFT JOIN `PROJECT.sb_marts.dim_firm` AS f USING (firm_id)
   ```

6. Leave **Use Legacy SQL** off. Click **Connect** (top right).
7. On the fields screen:
   - set `source_url` to **Type → URL**;
   - check that `action_date` and `available_date` are **Date**;
   - rename the data source (top left) to `Switchback — public FDA actions`.
8. Click **Data credentials** (top bar) and confirm it is **Owner's credentials**, so viewers do
   not need BigQuery access. Click **Create report**, then **Add to report**.

## 2. Build the page

1. Rename the report (top left) to `Switchback — public FDA actions (factual records)`.
2. **Text box** at the top (Insert → Text), with exactly this text:
   > Public FDA records (recalls, warning letters, import alerts, inspection classifications),
   > each linked to its FDA source. A record is a fact about that action only. Signals are for
   > review, not evidence of a quality defect. Not medical advice. Source:
   > github.com/Gnanasudharsan/switchback-generic-quality-signals
3. **Time series** (Insert → Time series chart):
   - Dimension: `action_date`, set to **Year Quarter**.
   - Breakdown dimension: `action_type`.
   - Metric: **Record Count**.
   - Title: `FDA actions per quarter, by type`.
4. **Controls** (Insert → Drop-down list, then Insert → Date range control):
   - drop-down on `action_type`;
   - drop-down on `firm_name` (with search on);
   - a date range control.
5. **Table** (Insert → Table):
   - Dimensions: `action_date`, `firm_name`, `action_type`, `category`, `source_url`.
   - Metric: **Record Count**. Sort by `action_date`, descending.
   - Style tab: rows per page 25. `source_url` shows as a link because its type is URL.
   - Title: `Records (each links to its FDA source)`.
6. Optional: Theme and layout → **Simple** (light) for consistency with the site.

## 3. Share it publicly

1. Click **Share**, then **Manage access**.
2. Under **Link settings**, choose **Anyone with the link can view**. Click **Save**.
3. Click **Copy link**.
4. Send the link back here. It will be added to the README and the site's Methods & data page,
   and recorded in `docs/requests.md`.

## Keep it working

Sandbox tables expire 60 days after they were last built. These tables expire on **2027-02-10**.
Before then, run `make models`, which rebuilds them with `CREATE OR REPLACE` under the same names.
The report then keeps working with no change. If a table has expired, the report shows a data-set
error until `make models` is run again.
