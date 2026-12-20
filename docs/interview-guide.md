# Interview guide

A demo script, an architecture walk-through and ten likely questions, each answered from what is
in this repository. Numbers come from results files ([numbers-trace.md](numbers-trace.md)).

## Two-minute demo script

Open <https://switchback-signals.vercel.app>.

1. **Home (15 s).** "Switchback asks whether we can spot a bad generic batch before the recall,
   from public FDA data and from how patients use the drug. Everything is built to be checked: a
   pre-registered protocol, a deviations log, and every number from a results file."
2. **Backtest (35 s).** "This is the real-data test. 684 real recalls, 2014–2024, each matched to
   up to three comparable products from other manufacturers with no recall. Five public signals.
   The composite fired before 14.3% of recalls and for 15.3% of the matched products without one:
   no detectable early signal, and that held in all 26 sensitivity analyses. I wrote the decision
   rule before looking at outcomes."
3. **Signal Lab (30 s).** "Behavioral signals need member data, so this is a simulation with
   synthetic members and fictional manufacturers, with defects of known size planted in. Only the
   Cox model, which compares a manufacturer with its concurrent peers, kept false alarms under 20%
   of no-defect replicates: 11.6%. CUSUM, MaxSPRT, empirical Bayes and my own composite failed."
4. **Recall drill (25 s).** "If a recall happens: 1,132 affected synthetic members and 45 pharmacies
   in 0.01 seconds, same-TE-code alternatives, and outreach drafts in four languages, all waiting
   for human approval. The same logic produces FHIR R4 and answers CDS Hooks."
5. **For pharmacists (15 s).** "This is the CDS Hooks service on the public sandbox: ordering
   metformin shows an info card; amlodipine shows none, as expected."

Close: "The honest result is negative on public data, and the simulation says which behavioral
method is worth testing on real data."

## Architecture walk-through

1. **Ingest** (`switchback/ingest/`). Each source has a cached, rate-limited fetch, then validation
   and staging to Parquet. Batch load jobs write to BigQuery `raw_*` datasets. Two sources are files
   saved by hand because their sites block automated clients; I don't work around that.
2. **Identity** (`switchback/identity/`). Firm mentions from every source are resolved with exact
   identifiers first, then normalization and a fuzzy threshold chosen on a dev split. Results are
   evaluated on a held-out split, and ambiguous matches stay unlinked.
3. **Models** (`dataform/`). Dataform builds staging, intermediate and mart tables (35 tables, 84
   assertions) with `CREATE OR REPLACE` only, since the sandbox allows no DML.
4. **Extraction** (`switchback/extract/`). A local model reads warning letters into structured
   output. Every quote is checked verbatim, and scores are computed against the regulations each
   letter cites.
5. **Backtest** (`switchback/backtest/`). It runs once, from a tag, on a clean tree, and refuses
   incomplete outputs. Results carry provenance: commit, clean-tree flag, snapshot date, seeds.
6. **Simulation** (`switchback/simulate/`, `sim/`). Synthea members plus a dispensing simulator
   with planted defects, a hashed plan, and a Monte Carlo grid with progress files and completion
   markers.
7. **Recall, FHIR, CDS Hooks** (`switchback/recall/`, `fhir/`, `cdshooks/`). FastAPI service on a
   Vercel function; synthetic catalog only.
8. **Site** (`site/`). Next.js static export; `switchback export-site` writes the JSON it reads.
   Playwright and Lighthouse run against production.
9. **Ops.** CI runs lint, types, tests, the Dataform compile and the site build. A weekly read-only
   job checks table expiry and openFDA freshness through Workload Identity Federation.

## Ten likely questions

**1. Why the BigQuery sandbox?**
The budget is $0, and the sandbox needs no billing account. The cost was real constraints:

- no MERGE, INSERT, UPDATE or streaming;
- tables deleted 60 days after their last load;
- date partitions expire by partition date, which silently dropped historical rows in a test
  (D-010).

I turned those into design rules. Every table is `CREATE OR REPLACE`, every pipeline rebuilds from
scratch, large tables use integer-range partitions on a year column, and a check warns before
expiry. See [feasibility.md](feasibility.md) and [ADR 0001](adr/0001-free-tier-warehouse-and-modeling.md).

**2. Why pre-register?**
With five signals, many windows and many possible comparisons, it is easy to find something
after looking. I committed and tagged `protocol-v1` before examining any outcome data: recall set,
controls, signals, windows, primary test, decision rule. Every change went to
[deviations.md](deviations.md) first. Changes made after results exist, like the S4 bug fix
(D-026), are labeled post hoc and never replace the registered result.

**3. How did you handle confounding in the backtest?**
Through matching on what drives both signals and recalls:

- **Same ingredient, form and date.** Controls share the event's ingredient, dosage-form family
  and index date, so ingredient-wide trends, shortages and publicity affect both sides equally.
- **Clean controls.** Controls come from firms with no recall, warning letter or import alert in
  the window.
- **Matched test.** The test is a matched-set permutation, with a firm-cluster bootstrap for the
  interval.

The matching also created a bias I had to report: controls could barely fire S5, so S5's
apparent advantage is structural. A post-hoc comparison without the asymmetry gives Δ −0.2 points.

**4. What did the backtest show?**
No detectable early signal: 14.3% (11.9–17.2) of 684 recalls against 15.3% (13.8–17.0) of matched
controls, Δ −1.0 (−7.4 to 6.0), p = 0.53. The minimum detectable Δ was about 4.7 points, so a
smaller real advantage could have been missed. FAERS-based signals could be assessed for only 16
events, because manufacturer attribution in FAERS is weak for generics.

**5. How did you handle confounding in the behavioral signals?**
Two ways:

- **Pharmacy-driven versus patient-driven switches.** The simulator separates them, and switch
  classification (method a) recognizes patient-driven switches with 83–95% sensitivity, depending
  on churn, at 99.5–99.6% specificity. Pharmacy-driven switches come from price changes and
  stockouts.
- **Concurrent comparators.** The method that worked, Cox, compares each manufacturer with other
  manufacturers of the same molecule over the same weeks. Shared drift cancels out.

Fixed-baseline methods failed because switching drifts over time.

**6. Why was the first simulation wrong, and how do you know the second isn't?**
v1 started every member with no switch history, so baseline switch rates were too low and every
fixed-baseline method alarmed (D-030). I diagnosed it with observed-over-expected ratios and froze a
plan v2 by hash before any v2 replicate. I also fixed a second bug (D-033) before any replicate.
v2's residual observed-over-expected ratio is 0.93–1.01. Both versions are published side by side.

**7. How is the warning-letter extractor evaluated without labeling data?**
FDA letters cite the regulation for every charge, and a fixed table maps 21 CFR sections to
problem categories. That gives ground truth without human labels. Test split (510 letters):
precision 80.4% (77.8–82.8), recall 72.2% (69.4–74.8). A letter is rejected if any quote is not
verbatim, which happened for 22%. I kept that strict rather than tune it after seeing test results.

**8. How do you keep real manufacturers safe from unfair claims?**
Three rules, enforced in code and on the site:

- Behavioral scores exist only for fictional manufacturers.
- Real firms appear only through public FDA records, each linked to its source.
- Every signal is labeled "for review, not evidence of a quality defect", with the FAERS causation
  caveat.

The Looker Studio report uses only the regulatory timeline and firm names, not per-firm counts
that could read as a score.

**9. What would you change with more resources?**
Real dispensing data under a data use agreement, to test the Cox approach outside simulation.
Case-level FAERS access for the analyses that aggregate counts cannot support. Fluent reviewers for
the translated outreach. Scripted access to the two manual FDA sources, which would allow a fully
scheduled refresh.

**10. What are the limitations?**
The main result is negative. The behavioral results are simulated. Firm resolution trades recall
for precision (pairwise recall 0.520). FAERS is aggregate-only. The data refresh is local because
two sources are manual, so the scheduled job only warns about expiry and reports newer public data
([ADR 0008](adr/0008-scheduled-refresh.md)).

## Where to point in the code

| Topic | File |
|---|---|
| Provenance on every results file | `switchback/provenance.py` |
| Keys read in-process, never printed | `switchback/config.py` |
| Backtest decision rule | `switchback/backtest/` and `docs/protocol.md` |
| Simulation plan hash | `docs/simulation-plan-v2.sha256` |
| Quote verification | `switchback/extract/` |
| CDS Hooks service | `switchback/cdshooks/service.py` |
| Scheduled check | `switchback/refresh.py`, `.github/workflows/refresh.yml` |
