# Responsible use

Switchback studies how generic drug quality problems might show up in data. That subject touches
patients, pharmacists, and real companies, so these rules apply to all code, data, analyses, the
website, and anything written about the project. They are not optional and are checked in review.

## 1. No real patient data
- Member-level data (patients, prescriptions, dispensings, ER visits) is **synthetic only**, generated
  by Synthea and Switchback's own simulator.
- Real data used by the project is public and aggregated: FDA regulatory records, FAERS report
  counts, and Medicaid State Drug Utilization Data (state × quarter × NDC totals).
- No attempt is made to re-identify anyone in any data set.

## 2. Real manufacturers: public facts only
- A real manufacturer appears only next to public, factual regulatory records: recalls, warning
  letters, import alerts, inspection classifications, and adverse event report counts.
- Every such record links to its FDA source.
- Adverse event (FAERS) counts always carry this caveat: *reports are voluntary, can be incomplete or
  duplicated, are influenced by publicity, and do not establish that a product caused an event.*

## 3. Behavioral scores: synthetic, fictional manufacturers only
- Behavioral quality signals (switchback, early discontinuation, add-on therapy, ER use) are computed
  **only** on synthetic data with **fictional** manufacturer names such as "Halden Labs" or
  "Mireva Pharma".
- A behavioral score is never attached to a real manufacturer, product, or NDC.

## 4. Signals are for review, not conclusions
- Every signal is labeled **"signal for review, not evidence of a quality defect."**
- Scores are shown with their uncertainty. "Insufficient data" is a first-class result.
- No language that accuses, ranks, or disparages any company. Neutral, factual tone everywhere.
- Null results (for example, "no early signal before past recalls") are reported as prominently as
  positive ones.

## 5. Not medical advice
- Switchback never tells a patient to stop, start, or change a medication.
- Outreach drafts tell members to **talk to their pharmacist or prescriber** and are drafts only:
  a human must review and approve every message before it could be sent. The project sends nothing.
- AI-generated text is checked by automated guardrail tests (no stop/change instructions, required
  pharmacist/prescriber line, reading level reported).
- The Spanish, Chinese and Vietnamese templates are **unreviewed translations - demo only, not for
  member use**. Every non-English draft starts with that label, in the code, the docs and the site,
  until a fluent speaker has checked the template.

## 6. Data sources are used politely
- Each source's terms of use, rate limits, and robots.txt are respected.
- Requests are rate-limited, retried with backoff, and cached on disk so each document is fetched once.
- Large raw files stay on the developer's machine and are never redistributed through the repo.

## 7. Secrets and security
- API keys live outside the repo (`~/.switchback/keys.env`), are read inside the process, and are
  never printed, logged, or committed. See `SECURITY.md`.

## Short version (shown on the website)
- No real patient data. Member-level data is synthetic.
- Real manufacturers appear only with public FDA records, each linked to its source.
- Behavioral scores use fictional manufacturers only.
- Every signal is a signal for review, not evidence of a quality defect.
- Not medical advice. Talk to your pharmacist or prescriber.
