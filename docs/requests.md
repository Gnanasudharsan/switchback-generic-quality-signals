# Requests ledger

> **Status after R-051 (2026-12-20).** Phase 9 work done except the release; nothing is running.
>
> - **Phase 8:** still untagged, waiting for the Looker Studio report link (R-050.1). The account
>   that owns the sandbox project is the active gcloud account on the build machine.
> - **Phase 9 done:** weekly read-only refresh check through Workload Identity Federation (green on
>   GitHub; ADR 0008); README rewrite with results table, architecture diagram and demo GIF;
>   `docs/blog-post.md`; `docs/interview-guide.md`; D-038 (expiry extension dropped), D-039 (site
>   label repeat, fixed; production Playwright 44/44).
> - **USER ACTION REQUIRED:** send the Looker Studio link; review U-42 to U-51; approve the
>   `phase-8` tag; then approve tagging `v1.0.0` and publishing the GitHub release.

<details><summary>Previous status (after R-049)</summary>

> **Status after R-049 (2026-12-13).** Phase 8 deployed and stopped before the `phase-8` tag, as instructed. Nothing is running.
>
> - **Tags:** `phase-6` (e331ce9) and `phase-7` (3243288) pushed; `phase-5` left where it is (U-27, CHANGELOG note).
> - **Phase 8:** site https://switchback-signals.vercel.app (Vercel, production on `main`, 8 pages, every number from exported JSON). CDS Hooks demo https://switchback-cds-hooks.vercel.app (Vercel function; HF Docker Spaces need a paid plan, D-036, ADR 0007). Public CDS Hooks sandbox check passed. Playwright 44/44 on production; Lighthouse 100 in every category on every page, mobile and desktop (D-037 fixed). Repo homepage, README link and badges set.
> - **USER ACTION REQUIRED:** build and share the Looker Studio report (`docs/looker-studio.md`) and send the link; review U-42 to U-49; approve the `phase-8` tag.
> - **Deviations:** D-036 (stack change, approved), D-037 (missing site icon).

</details>

<details><summary>Previous status (after R-048)</summary>

> **Morning status after unattended run R-048 (written 2026-12-13).** Nothing is running (no jobs, HAPI container removed). Tag `phase-5` pushed; no phase-6 or phase-7 tag (as instructed). All commits pushed; CI status in the final message of the session and the last ledger commit.
>
> - **Done by phase:**
>   - **Phase 5 (tagged `phase-5` on 086de07, CI green):** registered S4 primary kept; post-hoc corrected S4 in two variants: (a) 40/297 = 13.5%, Δ +7.5 (2.5–12.4); (b) 11.1% vs 6.0%, Δ +5.2 (2.1–8.1), Holm 0.002. Composite decision unchanged in both: **no detectable early signal** (D-031; S4 reported as a hypothesis only). S5 asymmetry-free checks: OAI-only Δ +2.6 (−2.1 to 8.1); letter-eligible events Δ −0.2 (−3.2 to 3.5), so S5 is not presented as validated. Lead time stated as conditional on the 98 hits.
>   - **Phase 6 (done, not tagged, pending your review):** D-030 diagnosed as a simulator cold start (0 switches in weeks 0–3; later-baseline O/E 0.96–1.04). Plan v2 hashed before any replicate (`7039c796…1917c302f`, D-032), v1 archived to `results/simulation/v1/`. D-033 (stockout marker) fixed before any v2 replicate.
>   - **Phase 7 (in progress, synthetic only, not tagged):** recall response CLI and `POST /recall-response` (demo: 1,132 affected members, 45 pharmacies, 0.015 s; outreach en 863 / es 160 / vi 48 / zh 61); FHIR R4 bundle validated on a local HAPI FHIR 9.0.0 server (found D-035, non-UUID `urn:uuid`; after the fix 0 errors, 61/61 created, 40/40 references resolve); CDS Hooks discovery and cards; outreach templates with guardrails; `qwen3:14b` drafts 8/8 pass guardrails but are not more readable (FK 8.1–12.7 vs 10.0–10.2), so templates stay the default (D-034, U-39).
>   - **Phase 8 prep (not deployed, not tagged):** Next.js static site with all routes, light/dark, Backtest, Signal Lab and Recall pages from exported JSON; `switchback export-site` with tests; site lint, format and build in CI.
> - **Phase 6 v2 headline** (`results/simulation/v2/evaluation.json`, 4,500 replicates, clean tree c47bdb1): only **Cox passes** the 20% family-wise false-alarm rule: 104/900 = 11.6% (9.6–13.8). Self-controlled 55.4%, CUSUM/MaxSPRT 99.1%, empirical Bayes 48.0%, composite 74.1% all **fail**. Composite acceptance **not met** (57 / 96 / 78 / 99% at RR2/RR3 × 20k/50k, target 80%). Cox detects RR 2 in 47–88% and RR 3 in 90–100% at ≥ 20,000 members; median 26 weeks to detection. Residual switch O/E 0.93–1.01.
> - **Running:** nothing.
> - **Decided unattended, pending your review:** U-25 to U-41 (table under R-048 below; U-14 to U-24 from R-047 still open). Key ones: U-27 tag placement on 086de07; U-28 D-030 fix as a warm-up; U-34 CDS sandbox not tested; U-35 non-English templates need fluent reviewers; U-39 templates stay default; U-40/U-41 HAPI round trip and the D-035 fix.
> - **Blocked, needs you:**
>   - Phase 6 and Phase 7 tags (withheld per instruction).
>   - U-27: moving the pushed `phase-5` tag to a `chore(release)` commit needs your approval (moving a pushed tag).
>   - CDS Hooks public sandbox: needs a public URL (Hugging Face Space deploy, Phase 8).
>   - Any method change for (b), (d), (e) or the composite after the v2 failures would be a plan v3 and needs your decision; nothing re-run because of results.
> - **Deviations this run:** D-031 to D-035.
> - **Commits this run (34 before this ledger commit, all pushed):** 54de17d, 5f0a25a, 69296d5, 086de07 (tag `phase-5`), e746acf, 5357d6d, 63df630, 05556e5, bd61457, a896ac5, e9f55f1, 6310531, 7dd42cf, 72b2753, d38e24f, 34e0713, f39e560, e1e099f, 76e8f73, 0315218, 400e6d4, ea4ea14, 3608fbf, c47bdb1, d9d7138, 644a9b0, 1b7500f, 5c3604b, 92ed5ea, aa00033, 146ce8f, e940000, 4fadef7, a76e0d3, and this ledger commit.

</details>

<details><summary>Previous status (after R-047)</summary>

> **Status after unattended run R-047 (written 2026-12-13, about 02:45 UTC).** Nothing is running. No phase-5 or phase-6 tag. All commits pushed; CI green through ea84b20 (the docs commit 2f07163 and this ledger commit are checked last; see the final message).
>
> - **Phase 5 (done, pending your review):**
>   - The analysis-v1.1 run finished with exit 0 (D-024 fix, SA13/SA14 from D-025).
>   - Write-up `docs/backtest-results.md`, plus tables, event index, timelines, numbers trace and failed steps.
>   - Headline (`results/backtest/primary.json`), composite of five public signals over 684 recalls:
>     - Fired before 14.3% of recalls (95% CI 11.9–17.2), against 15.3% of matched controls (13.8–17.0).
>     - Δ −1.0 points (−7.4 to 6.0); permutation p = 0.528; MDE 4.7 points.
>     - Decision: **no detectable early signal**, unchanged in all 26 sensitivity analyses.
>     - Only S5 (regulatory actions) is informative (Holm p = 0.0005). Part of its difference comes from warning letters and import alerts, which controls cannot have by construction: S5 without inspections fired for 19/588 events and 0/1,975 controls (limitation, U-17).
>     - Lead time among the 98 hits: 26.1 weeks (18.6–35.6) by data date, 17.0 (13.4–20.1) availability-adjusted.
>     - SA13 read 638 drug-quality letters, as expected.
> - **Phase 6 (in progress, pending your review):**
>   - Plan v1 frozen by hash before any replicate.
>   - Synthea population, simulator, methods (a)–(f), CLI and 18 unit tests.
>   - 2,700-replicate Monte Carlo grid; evaluation, post-hoc diagnostics and write-up `docs/simulation-results.md`.
>   - Results (`results/simulation/v1/evaluation.json`):
>     - Acceptance check met on its metric: composite 96–100% at RR ≥ 2, ≥ 20,000 members, low churn. But the composite also alarms in 99% (98.1–99.5) of no-defect replicates; the chance level is 59–79%.
>     - CUSUM/MaxSPRT: 100% family-wise false alarms. Empirical Bayes: 98.2%.
>     - Cox: 11.7% (7.8–17.2) family-wise false alarms; detects RR ≥ 2 at ≥ 20,000 members in 45–95% of replicates (20 per scenario).
>     - Self-controlled (b): low power everywhere.
> - **Blocked, needs you:**
>   - **D-026:** S4 share lookup by `firm_id` leaves 380/684 events without a share series. Not fixed; a fix changes analysis logic after results.
>   - **D-030:** the simulator's switch rate drifts up after baseline (O/E 1.10–1.20; dental 0.99–1.01), so the fixed-baseline methods (d) and (e) alarm everywhere. Not fixed; a burn-in or concurrent expected counts needs plan v2, a new hash and a full re-run.
>   - Phase 5 and Phase 6 tags wait for your review.
> - **Decided unattended, pending your review:** U-14 to U-24 (listed under R-047 below), plus deviations D-027 (before any replicate), D-028 (before any metric), D-029 (provenance bug) and D-030 (finding).
> - **Commits this run:** f6596a0, 0d9ddb1 (tag `analysis-v1.1`), ef39452, 8c11b66, 70c9ce7, 1d2dfe0, c103cec, 10f016a, 1b75d63, 50ba943, bec6aff, d8858b4, fedbe53, 674f05c, 02b33c2, 67d19c2, ae5aa30, ea84b20, 2f07163, and this ledger commit.

</details>

<details><summary>Previous status (after R-041)</summary>

> **Status after unattended run R-041 (written 2026-12-12 16:15 EST).** Owner approved Phase 4, including U-9 to U-13, and the phase-4 tag (R-043).
>
> - **Done (all pushed; CI green through 3431b5a):**
>   - Test run on frozen prompt v4 finished 16:04: 510/510, 395 accepted, 115 rejected; completion marker written.
>   - Evaluation per D-021: `results/warning_letter_extraction_eval.json` (test) and `results/warning_letter_dev_eval_v4.json` (dev, same format), both on clean trees (b03039b, 8628c57).
>   - BigQuery: extractions batch-loaded (638 rows per raw table); `make models` 35 tables, 84 assertions pass (364c95d); extract tag 1 table, 3 assertions pass (3431b5a).
>   - Docs: data catalog, ADR 0006 outcome, D-022, failed-steps row 16, evaluation results section, numbers trace, README status, CHANGELOG draft.
> - **Headline test results** (Wilson 95%; `results/warning_letter_extraction_eval.json`):
>   - End-to-end (primary): micro precision 80.4% (77.8–82.8), recall 72.2% (69.4–74.8); F1 0.761, macro F1 0.708.
>   - Accepted only: precision 80.4% (77.8–82.8), recall 88.6% (86.3–90.5); F1 0.843.
>   - Strict (ambiguous disagreements as errors), end-to-end: precision 77.6% (74.9–80.1), recall 66.7% (63.9–69.4); 120 ambiguous disagreements listed.
>   - Letters rejected for altered quotes: 22.2% (18.8–26.0) of 510; dev 14.2% (9.2–21.3) of 127. Failed quotes: 273 omitted or changed words, 9 ellipsis, 4 hallucinated. Cut-off answers: 2, neither letter rejected because of the cut.
> - **Running:** nothing.
> - **Decided unattended, pending your review:** U-9 to U-13 in R-041.
>   - U-9: quote-audit fix for cut-off attempts (D-022), made after the run and before any score was reported.
>   - U-10: ran the Dataform `extract` tag (not part of `make models`) with the same command and credentials; results file added.
>   - U-11: README marks Phase 4 "complete, pending owner review" (no tag).
>   - U-12: `extract_guarded.sh` now starts `caffeinate -i -w $$` itself (edited after the run ended).
>   - U-13: "letters rejected after cut answers" counts only letters whose every attempt was cut; a cut followed by altered quotes counts as an altered-quote rejection.
> - **Blocked, needs you:** nothing. Phase 4 approved and tagged `phase-4` (R-043). Next: Phase 5, which runs on real outcome data and waits for your go-ahead.
> - **Not re-run:** R-041.D (MGPS and R cross-checks) was already done in D-020; not repeated.

</details>

Every instruction from the owner, with status and the commit that satisfies it.
Status: `done` · `in progress` · `pending` · `blocked (reason)`.

## R-001 — Build Switchback (master spec), 2026-12-01

The full spec was given in the first session: product definition (section 0), safety/legal/honesty
rules (1), locked stack (2), data sources (3), git/GitHub rules (4), working method (5), phases 0–9
with acceptance criteria (6), and the start instruction (7). `CLAUDE.md` holds the condensed version.

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-001.0a | Show git identity, gh auth, gcloud project, keys.env variable names, Phase 0 plan | done (in session) | — |
| R-001.0b | Install local commit-msg hook stripping AI attribution (not committed) | done | (local only) |
| R-001.0c | Repo layout, Makefile targets, CI (lint, tests, Dataform compile, site build) | done | phase-0 |
| R-001.0d | CLAUDE.md, requests.md, responsible-use.md, SECURITY.md, README, CHANGELOG, LICENSE | done | phase-0 |
| R-001.0e | Feasibility spikes: dataset, load, CTAS, DML blocked, expiration, BQML ARIMA_PLUS + DETECT_ANOMALIES, Dataform run, openFDA + Gemini status codes; docs/feasibility.md + ADR 0001 | done: all 8 spikes pass (docs/feasibility.md, ADR 0001) | phase-0 |
| R-001.0f | Create public GitHub repo with description + topics; commit, tag phase-0, push, CI green | done | phase-0 |
| R-001.1 | Phase 1 — landscape, literature, pre-registered protocol (tag protocol-v1) | done: landscape 21 sources, literature 45, protocol tagged before outcome data | protocol-v1, phase-1 |
| R-001.2 | Phase 2 — ingestion | done (R-005 to R-015) | phase-2 |
| R-001.3 | Phase 3 — identity resolution + Dataform models (full text below) | done (tag phase-3) | |
| R-001.4 | Phase 4 — warning-letter extraction, auto-evaluated | done (R-024 to R-043) | phase-4 |
| R-001.5 | Phase 5 — historical backtest | done (R-044 to R-048) | phase-5 |
| R-001.6 | Phase 6 — synthetic members + behavioral signals | done (R-047 to R-049) | phase-6 |
| R-001.7 | Phase 7 — recall response, FHIR, CDS Hooks, AI drafts | done (R-048, R-049); public sandbox test in Phase 8 | phase-7 |
| R-001.8 | Phase 8 — website, dashboard, deployment | in progress (R-049) | |
| R-001.9 | Phase 9 — hardening, docs, v1.0.0 | in progress (R-051): refresh check, README, blog post, interview guide done; release waits for `phase-8` | |

### R-001.3 full text (Phase 3, from the master spec)

- Product identity: NDC -> labeler -> product -> ingredient/RxCUI -> dosage form/strength -> Orange
  Book TE code. Distinguish manufacturers vs repackagers/relabelers/distributors where data allows,
  and document what can't be resolved.
- Firm entity resolution across recalls, warning letters, import alerts, inspections, FAERS
  manufacturer fields, and NDC labelers: normalization + fuzzy matching with transparent rules;
  evaluate on a held-out set created from exact identifier matches (FEI/DUNS/labeler codes where
  present), report precision/recall, and keep ambiguous matches unlinked.
- Dataform models (tables only, with assertions): staging, intermediate, marts: dim_product,
  dim_firm, fct_recall_events, fct_warning_letters, fct_import_alerts, fct_inspections,
  fct_faers_weekly_by_firm_product, fct_sdud_quarterly_share, mart_regulatory_timeline.
- Assertions: unique keys, not null, accepted values, date sanity, referential integrity.
- Acceptance: `make models` builds all tables from scratch; all assertions pass; entity-resolution
  metrics reported.

## R-002 — Use a new no-billing GCP project for the sandbox, 2026-12-01

The gcloud default project (`switchback-ga-123456`) does not exist for the active account. The owner
first chose `aiengineer-516423`; it has billing linked, so it is not a sandbox. The owner then chose
to create a new project with no billing account. Status: **done**. `switchback-sbx-12012012`, billing
verified off, DML verified blocked. Commit: phase-0.

## R-003 — Keys pasted in chat must be rotated, not used, 2026-12-01

Under the working rules, keys pasted in chat are never used. The owner rotated the openFDA key,
Gemini key and Hugging Face token. Before any API call, the new values were checked to differ from
the pasted ones (hash comparison, values never printed). Status: **done** (D-004). Commit: phase-0.

## R-004 — Start setup from scratch, 2026-12-07

The owner asked for a clean, ordered setup checklist: gcloud project, Application Default
Credentials, new keys, and the keys file. Status: **done** (given in session; captured in README
"Develop" and `docs/feasibility.md`).

## R-005 — Ingest manual files; explain failed steps; visible progress; log running steps, 2026-12-09

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-005.1 | Ingest the hand-saved inspections spreadsheet and import alerts 66-40 / 99-32 | done: inspections 347,201 rows, Red List 576 firms (476 on 66-40, 100 on 99-32), 0 rejected. The import-alert parser was rewritten for the real page layout (no FEI numbers are shown) | phase-2 |
| R-005.2 | Explain each "failed" background step; confirm nothing committed or cached is affected | done: every failure (exit 144) was a run I stopped on purpose, to restart with a fix (concurrency, memory, dropped FAERS series, slow parser). None had reached a commit or a manifest write. Checked: 24,310 cache entries, 0 corrupt (SHA-256 re-verified), no orphan files, no partial SDUD extract. Cache writes are now atomic | phase-2 |
| R-005.3 | Unbuffered logs, and progress reported from files on disk | done: `make ingest` sets `PYTHONUNBUFFERED=1`; `switchback ingest-status` (`make ingest-status`) counts finished requests in the HTTP cache | phase-2 |
| R-005.4 | Log which steps are still running and when they should finish | see below | |

### Long-running steps (status at 2026-12-09 14:41 EST; first estimate at 14:05 was too early)

RxNorm finished at about 13:43 EST (5 tables, 0 rejected rows).

| Step | Progress (from `switchback ingest-status`) | Measured rate, 14:05–14:41 | Expected finish (EST) |
|---|---|---|---|
| FAERS count queries (`openfda_faers`) | 6,157 / 52,166 (12%) | about 60 per minute (below the 200 measured earlier; openFDA latency, 4 workers) | about 03:30 on 2026-12-10 |
| Labels + DailyMed (`labels`, runs after FAERS in the same process) | not started | — | about 04:30 on 2026-12-10 |
| Warning-letter full text (`fda_warning_letters`) | 132 / 638 (21%) | about 1 per 77 s (crawl delay 30 s plus page latency) | about 01:30 on 2026-12-10 |

The finish times are estimates from the measured rates; the step is done only when the source
appears as complete in `data/MANIFEST.json`.

## R-006 — BigQuery limits, table expiry, push without tag, 2026-12-09

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-006.1 | Report storage per dataset and largest tables; confirm SDUD filtered before load; partition and cluster large tables; report query bytes this month | done: SDUD was filtered to the NDCs of the 308 scope ingredients (every labeler, so study firms and same-ingredient controls). Large tables use integer-range partitions on year (D-010) and clustering by ingredient/labeler/NDC. Numbers in `results/ingest_summary.json` | (this commit) |
| R-006.2 | Report expiry per dataset; time a full rebuild; warn 14 days before expiry; runbook | done: `switchback check-expiry` (`make check-expiry`), `docs/runbook.md`. Measured: SDUD 1,448 s, other cached sources 132 s; FAERS, labels and letters are timed when their first runs finish; `make models` arrives in Phase 3 | (this commit) |
| R-006.3 | Push local commits now, no tag | done: pushed through `bfd45c0`, CI green | bfd45c0 |

## R-007 — FAERS 414 method, re-read spec, failed-steps table, 2026-12-09

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-007.1 | If long FAERS queries are split, do not double-count; mutually exclusive splits or report-ID dedup; test with a report matching two splits; state the method in D-011 | done: queries are not split (exclusive splits are as long as the original; report-ID dedup needs report downloads, which the spec forbids). A 414 is stored as `query_too_long` with no counts. Tests in `tests/unit/test_faers_split.py` | (this commit) |
| R-007.2 | Re-read CLAUDE.md and requests.md after compaction; confirm open items | done (in session) | — |
| R-007.3 | At the end of Phase 2, one table of every failed step | done: `docs/phase-2-failed-steps.md` (15 rows) | phase-2 |

## R-008 — Acetaminophen/ibuprofen FAERS: impact check, bulk-file exception, 2026-12-09

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-008.1 | Check whether pre-registered recall or control events are affected by `query_too_long`; list them; log as protocol-relevant before outcome data | done: ibuprofen (all unique series) and acetaminophen (the `quality` variants) are affected, covering up to 19 recall event ids (36 records) and their same-ingredient controls. Listed in `docs/faers-query-too-long-impact.md`, logged as D-011 before any count was examined | 3ea3b1f |
| R-008.2 | Approved limited exception: exact counts for `query_too_long` series from FDA's public quarterly FAERS files, processed locally, deduplicated by report id (latest version), same attribution rules, aggregate counts only to BigQuery, validated on other ingredients within a stated tolerance; D-012; data catalog | done: method and tolerance logged in D-012 before running; after the D-013 fix, validation reproduced all 3,931 sampled series exactly per day (`api_equivalent`) and within tolerance under dedup; 2,181 series / 62,125 daily rows loaded | 3ea3b1f, f472c44, cd54384 |
| R-008.3 | If not feasible: keep `query_too_long` and report Phase 5 with and without the affected events | committed for Phase 5 in either case (D-012) | 3ea3b1f |

## R-009 — Same release, version handling, failure diagnosis, disk guard, 2026-12-09

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-009.1 | Compare the API's `meta.last_updated` with the bulk export date; record both; wait or report the expected mismatch | done: 2026-10-28 vs 2026-12-07, both 21,054,159 records, so the same release. The run re-checks the totals and loads nothing if they differ (D-012) | (this commit) |
| R-009.2 | Confirm whether the API exposes only the latest version of each report; state it in D-012 | done: openFDA's field definitions say latest only, which holds for versioned reports; legacy unversioned duplicates are returned and counted twice. Both counting rules are computed and labeled (D-012) | (this commit) |
| R-009.3 | On validation failure, diagnose and report before deciding | done: the run loads nothing on failure and does not fall back; diagnosis comes first | (this commit) |
| R-009.4 | Stop extraction if free disk falls below 10 GiB | done: a guard checks every 20 s (28.1 GiB free at 15:20 EST) | — |

## R-010 — Counting rule for bulk FAERS series, 2026-12-09

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-010.1 | `api_equivalent` primary, dedup as the sensitivity analysis; record in D-012 and protocol.md's deviations section as decided before outcome data | done: D-012 updated; pointer-only Deviations section added to `docs/protocol.md` (SA11) | (this commit) |
| R-010.2 | In Phase 5, report whether any conclusion changes between the two rules for the affected events | pending (Phase 5) | |

## R-011 — Bulk extraction looked stalled overnight, 2026-12-10

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-011.1 | Parts per hour over the last 9 hours, from markers | done: 15:00 524 · 16:00 59 · 17:00 0 · 18:00 3 · 19:00 18 · 20:00 28 · 21:00 4 · 22:00 23 · 23:00 78 · 00:00 1 · 01:00 14 (to 01:00); 752 complete at 01:00, not 385 | — |
| R-011.2 | Process alive and making progress; retry/backoff/throttling in the log | done: all alive, 4 workers active while awake; no retry, backoff or throttle lines; 9 FAERS `ConnectError`s during sleep | — |
| R-011.3 | Did the Mac sleep; are jobs competing for bandwidth | done: yes. `pmset -g log` is empty on this macOS; the unified log shows "Entering Sleep state due to 'Clamshell Sleep'" at 16:09, then dark wakes only. No competition: awake throughput 25–27 MB/s, the same as at the start | — |
| R-011.4 | Fix the cause; revised finish times | done: caffeinate until the chain exits; failed-steps row 10. Times below assume the lid stays open and the Mac is on power | (this commit) |

### Revised finish times (measured at 01:06 EST, Mac awake)

| Step | Progress | Rate | Expected finish (EST, 2026-12-10) |
|---|---|---|---|
| Bulk extraction | 844 / 1,799 partitions, 61.3 GiB left | 25 MB/s | about 01:50 |
| FAERS API queries | 26,986 / 52,166 | about 200 per minute | about 03:15 |
| Labels (same process, after FAERS) | not started | — | about 04:15 |
| Warning-letter text | 358 / 638 | 2 per minute (30 s crawl delay) | about 03:25 |
| Overnight chain: FAERS re-run from cache, then bulk counts and validation | waits for FAERS+labels and extraction | — | about 05:00–05:30 |


## R-012 — Fix the reaction-term case bug and re-run, 2026-12-10

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-012.1 | Make reaction-term matching case-insensitive (as the API), with a test; log as D-013 before outcome data | done: D-013, protocol pointer, catalog, failed-steps row 14 | (this commit) |
| R-012.2 | Validation must also pass within every variant (99%), not only overall | done: `validate` reports `by_variant` and `series_outside_tolerance`; gate requires every variant | (this commit) |
| R-012.3 | Re-extract all partitions and rerun validation and load | done: 1,799/1,799 partitions; validation passed in every variant; tables replaced 14:55 EST | phase-2 |

## R-013 — Quarantine stale rows; audit every string match, 2026-12-10

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-013.1 | Mark the undercounted quality-variant rows stale now so Phase 3 can't read them; confirm replaced or removed after validation passes | done: quarantined, then the rerun (validation passed, 14:55 EST) replaced both live tables in full (2,181 series, 62,125 daily rows); stale copies kept to expire (owner) | (this commit) |
| R-013.2 | Audit every string match in the bulk pipeline (case, whitespace, punctuation) against openFDA; test and log any fix under D-013 | done: no further code change; results in `results/faers_match_audit.json`, recorded in D-013; 28 manufacturer-name variants found (API misses them too) | (this commit) |

## R-014 — Download host rate limit (429), 2026-12-10

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-014.0 | Stop all download attempts and retries now; no request to the host for 30 minutes | done: stopped 11:30:36 EST | — |
| R-014.1 | One test request; if 429, wait another 30 minutes, don't escalate | done: 12:00:40, HTTP 200 | — |
| R-014.2 | Restart from markers with 2 parallel downloads, exponential backoff with jitter on 429/5xx, Retry-After honored, cap on total retry time | done: restarted 12:00; settings in `f642459` (15 min cap per request) | f642459 |
| R-014.3 | Raw-file scan only after extraction finishes | done: after the 14:55 load; one partition at a time; 0 retries logged | (this commit) |
| R-014.4 | Log the incident in the failed-steps table | done: row 15 | (this commit) |
| R-014.5 | Revised finish time once downloads resume | done: 29 MB/s measured; 102.5 GB left at 12:06; extraction about 13:05 EST, validation and load about 13:10 | — |

## R-015 — Keep stale tables; lower-bound note; continue, 2026-12-10

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-015.1 | Keep the stale tables and let them expire | done | — |
| R-015.2 | Data catalog limitation: exact, case-sensitive name matching makes attribution coverage a lower bound | done (with the unique-attribution exception and measured variant counts) | fbb02fb, 8027331, (this commit) |
| R-015.3 | Raw-file scan after the rerun, validation, Phase 2 release | done: scan (no further fix), validation 3,931/3,931 in every variant under both rules, release tagged `phase-2` | phase-2 |

## R-016 — Start Phase 3; measure manufacturer-name variants first, 2026-12-10

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-016.1 | Continue to Phase 3 | done (tag phase-3) | a874c83 |
| R-016.2 | Before deciding how FAERS handles manufacturer-name variant spellings, measure per firm how many reports the variants add and how many unique-attribution reports fail to exclude a variant-named firm; owner decides with those numbers, before any outcome data | measured (`results/faers_name_variants.json`); owner decision pending | |

### Phase 3 plan

1. **Firm mentions** from staged Phase 2 files: NDC labelers (labeler code), FAERS manufacturer names (via NDC products), recalls (firm name; labeler code from product NDCs), warning letters (company; FEI numbers quoted in letter text), import alerts and inspections (FEI), SPL labelers/registrants (DUNS), Orange Book applicants (application number).
2. **Resolution rules, in order:** (a) exact identifiers: same labeler code, FEI or DUNS held by the named entity itself; (b) normalized-name equality (case, punctuation, spacing, legal suffixes); (c) fuzzy name match only when one candidate firm clearly wins; otherwise unlinked. Every link stores its rule.
3. **Evaluation:** truth = clusters formed by exact identifiers plus identical raw names; split by identifier hash into dev (tune the fuzzy threshold) and test (report). Pairwise precision and recall of the name rules on test, with bootstrap 95% CIs; false-positive examples listed (truth is incomplete, so precision is a lower bound).
4. **Variant measurement (R-016.2):** count queries per ingredient for every manufacturer name openFDA reports, resolved to firms; per firm the reports under variant spellings and the unique-attribution reports that also name another firm's variant. Results file, then the owner decides (D-015 if anything changes).
5. **Dataform** (tables + assertions): staging, intermediate and the nine marts in R-001.3; `make models` builds from scratch.
6. **Product identity:** `dim_product` at product-NDC grain with labeler, firm, ingredient RxCUI, dose-form family, strength, Orange Book TE code via application number, and role (manufacturer vs repackager/relabeler) from NDC `is_original_packager` and SPL establishment operations; what can't be resolved is documented.

## R-017 — Recall eligibility recovery, repackager check, inspection timing, push, 2026-12-10

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-017.1 | For the 4,889 records citing NDCs missing from the current directory, recover generic (ANDA) status from historical NDC data in sources already in the pipeline (RxNav NDC properties/history incl. inactive NDCs; archived SPL marketing category where available). No new source, no free-text parsing. Validate first: agreement on ANDA status on NDCs present in both the current directory and the historical source; use recovered records only if agreement >= 98%. Leave the 5,930 no-NDC records excluded. Report events by recall year before and after recovery. Log D-017 before any Phase 5 analysis, stating which set is primary (recovered, if validation passes) and which is the sensitivity analysis | done: ANDA agreement 98.29% (5,318 NDCs); recovered primary (684 events), current sensitivity (377); D-017 | |
| R-017.2 | Validate "missing is_original_packager means repackager" on products with a known answer (e.g. Orange Book applicant / labeler = application holder); report the error rate; above 5%, flag those products role-unknown | pending | |
| R-017.3 | Make "S5 without inspections" a required Phase 5 analysis; note in D-016 that the inspection end date biases regulatory signals toward looking earlier | done (D-016 resolution and protocol pointer updated) | |
| R-017.4 | Push the local Phase 3 commits now (no tag) | done | a874c83 |
| R-017.5 | Report the FAERS variant numbers when the measurement finishes | pending | |

## R-018 — Recover the dosage form from RxNorm too, 2026-12-10

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-018.1 | Recover dosage form from RxNorm with a documented RxNorm dose form → protocol family mapping table, committed before the agreement check runs | done | bc2b44a |
| R-018.2 | Measure family-level agreement on NDCs in both sources; same 98% bar; reported separately from ANDA agreement | done: 98.95% (75,554/76,359) | |
| R-018.3 | Recovered set primary only if BOTH checks pass; otherwise current primary and recovered the sensitivity analysis | done: both pass, recovered primary (enforced in `make models`) | |
| R-018.4 | Log the mapping and both agreement rates in D-017 before any Phase 5 analysis | done | |

## R-019 — Recovered set primary; variants, then the Phase 3 summary, 2026-12-10

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-019.1 | Recovered set primary (pre-committed rule); keep the 377-event current set as the sensitivity analysis; in Phase 5 report whether any conclusion changes between the two sets | done (D-017); Phase 5 requirement recorded | |
| R-019.2 | Finish the FAERS variant measurement; report the numbers and a recommendation | done: reported; recommendation firm-level attribution (D-015 if approved) | |
| R-019.3 | Then the full Phase 3 summary, including the phase's failed-steps table, before tagging phase-3 | done (summary given 2026-12-11; see R-023) | |

## R-020 — Firm-level FAERS attribution before the tag, 2026-12-10

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-020.1 | "Yes, before the tag": adopt firm-level FAERS attribution (D-015) before tagging phase-3 | done (D-015; models rebuilt) | |

Owner's answer to "Adopt firm-level FAERS attribution (D-015) before tagging phase-3?". The
handling of the 15 ingredients whose queries are too long was not chosen explicitly; the default
in D-015 (not assessable for S1–S3 in the primary, per-name counts kept in SA12) applies unless
the owner extends the D-012 exception before Phase 5 (decided in R-022.1: default kept).

## R-021 — One-place D-015 summary; run log location, 2026-12-10

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-021.1 | Before the release, summarize in one place: the R-016.2 results (pairs with variants, size of change, most affected ingredients/firms); why D-015 was chosen, who approved it and when, and confirmation it was logged before any firm-level series was fetched; whether D-015 changes the primary or adds a sensitivity analysis, and how Phase 5 reports it | done: `docs/faers-attribution-d015.md` | |
| R-021.2 | Move the run log from `logs/` to `data/logs/` and gitignore `logs/` before the next commit | done | |

## R-022 — Too-long ingredients decided; push; finish run, rebuild, summary, 2026-12-10

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-022.1 | Keep the default for the 15 too-long ingredients: firm-level series not assessable for S1–S3 in the primary (37 of 684 events), per-name counts stay in SA12. Phase 5 reports primary results with and without those 37 events, and notes in limitations that the excluded ingredients are mostly multi-manufacturer OTC products, so the exclusion is not random. Log in D-015 and the ledger | done (D-015) | |
| R-022.2 | Push 9b2f65d now (no tag) | done | 9b2f65d |
| R-022.3 | Continue the firm-level run, then rebuild, then the Phase 3 summary before tagging | done: run finished, models rebuilt (35 tables, 84/84 assertions); summary given; done | 7900a1c |

## R-023 — Tag phase-3, 2026-12-11

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-023.1 | "Yes, tag phase-3": release commit, tag phase-3, push | done | (release commit) |

## R-024 — Unattended run: Phase 4 extraction, then Phase 5 code on synthetic fixtures, 2026-12-11

Owner asleep (~5–6 h). Rules: reversible choices are taken and marked **decided unattended -
pending owner review**; irreversible or protocol-changing steps stop and are listed as
**blocked**. No phase-4 tag; no Phase 5 analysis on real data.

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-024.B1 | CFR ground truth (regex, tested), documented category mapping with ambiguity flags, docs/code parity test; commit and push before any LLM output is compared | done | (this commit) |
| R-024.B2 | Seeded 20/80 dev/test split stratified by year; commit before any LLM run | done: 128 dev / 510 test letters (96 / 400 with ground truth), `results/warning_letter_split.json` | (this commit) |
| R-024.B3–B6 | Gemini extractor, quota check, dev-only prompt iteration, frozen prompt, test-set evaluation | extractor built and tested (d5e64fb); **blocked on the free-tier daily quota (20 requests/day/model)**: dev set in progress, prompt not frozen, no test-set letter run | d5e64fb |
| R-024.B7–B9 | BigQuery load, Dataform staging model and assertions, docs, Phase 4 summary (no tag) | loader, `stg_letter_extractions` (tag `extract`) and assertions written and compiled; not loaded (only the frozen prompt's output is loaded); ADR 0006, D-018 written | (this commit) |
| R-024.C | Phase 5 analysis code tested only on synthetic fixtures | done: S1–S5, S3b, composite, controls, metrics, inference and a registry of every required analysis (`switchback/backtest/plan.py`); 35 synthetic-fixture tests; no real event or outcome table opened. Not run on real data | ec34c14 |

**Decided unattended - pending owner review:**

- **U-1 Ground truth = charge citations.** Only `21 CFR` references directly after `(`, `[`,
  `(see` or `(see also` (and the rest of their list) count. Boilerplate (`21 CFR 211.34`
  consultant advice in 395 letters, `parts 210 and 211`, footnote "See also 21 CFR" in API
  letters) does not. 142 of 638 letters have no charge citation and are left out of the
  evaluation (counted). Rule and tests: `switchback/extract/cfr.py`,
  `tests/unit/test_extract_cfr.py`.
- **U-2 Category mapping.** 60 keys for Part 211 (20 marked ambiguous with an alternative);
  every other section maps to `other`. Table: `docs/warning-letter-cfr-categories.md`.
  Ambiguity rule: a missed category supported only by ambiguous citations, or an extra
  category that is the alternative of an ambiguous citation in the letter, is reported as an
  ambiguity disagreement and not counted as an error.
- **U-3 Model `gemini-3.6-flash`, pinned and verified per response.** The API silently served
  `gemini-3.7-flash` with 3.8 and `gemini-3.5-flash` with 3.6; `gemini-2.5-flash` is closed to new
  users; `gemini-3.8-flash` answered 503 "high demand". 3.6 answers as itself. Not switched
  during the run.
- **U-4 Evaluation details** (ADR 0006, D-018): quotes verbatim after whitespace normalization;
  one retry with reasons; rejected letters count as empty predictions; thinking level `low`.
- **Quota (measured 2026-12-11):** the key is on the Gemini **free tier** (429 quota id
  `GenerateRequestsPerMinutePerProjectPerModel-FreeTier`, 5 requests/min for gemini-3.6-flash).
  No rate-limit headers. **Daily limit reached at 02:3x EST: 429 quota id
  `GenerateRequestsPerDayPerProjectPerModel-FreeTier`, value 20** (about 15 of today's 20 went
  to model and quota probes). Resets at midnight Pacific (03:00 EST).

- **U-5 New dependencies `scipy>=1.14` and `numpy>=2.0`** (Gamma quantile for IC025, root
  finding for MaxSPRT and the minimum detectable Δ, seeded resampling). Both free, already
  transitive dependencies; now declared directly.
- **U-6 S4 "falls by" = change from the previous quarter.** A quarter q in −4..−1 fires when
  share(q) − share(q−1) < −3 SD of the three baseline changes (quarters −8..−5, ddof 1) and is
  ≤ −2 percentage points. A quarter with any missing share makes S4 not assessable.
  Alternative reading not implemented: fall relative to the baseline mean.
- **U-7 Inference details not spelled out in the protocol.** Bootstrap clusters are the
  *events'* firms, and each resampled cluster brings its events with their matched controls.
  The permutation test reassigns the event label among the assessable members of each matched set
  (sets without an assessable event and at least one assessable control are left out);
  two-sided, (1 + count)/(1 + n). Lead-time CI resamples firms of hitting events.
- **U-8 False alarms per product-year** counts controls with at least one alarm in W, divided
  by control product-years (52 weeks each). The protocol says "alarms in W", which could also
  mean every alarm (CUSUM restarts after an alarm). To be confirmed before Phase 5 runs.
- **Protocol observation (not changed):** SA1 sets S2 thresholds as "EB05 ≥ 1.5 and ≥ 3",
  which are MGPS (SA8) values, while primary S2 is the shrinkage IC. The registry marks the S2
  part of SA1 as needing MGPS. Any reinterpretation needs a deviation entry first.

**Blocked - needs the owner:**

- **B-1 Gemini free-tier daily quota (20 requests/day for gemini-3.6-flash).** **Option (a) chosen then paused 2026-12-11 (R-025, R-026); model decision pending.** All 638 letters
  need at least 638 requests (more with retries): about 7 days for the 128-letter dev set and 26
  more for the 510-letter test set, with no room for prompt iteration. Unattended rules forbid
  switching model or provider and adding billing, so the run continues only as far as each day's
  quota allows (dev first; `uv run switchback extract-letters --set dev --prompt v1` resumes).
  Options for the owner: (a) accept a multi-week run; (b) enable billing on the Gemini project
  (cost estimate needed first; violates $0 unless approved); (c) evaluate on a smaller random
  test subsample fixed now (would need a decision and a D-entry before any test result);
  (d) a second free model with its own per-model quota (each model has separate limits), which
  is a model switch the owner must approve, and would need re-running the dev set.
- **B-3 Groq too slow for Phase 4; local Ollama model proposed (R-027.1b).** Groq free tier for
  `openai/gpt-oss-120b`: 1,000 requests/day and 8,000 tokens/minute (headers), 200K tokens/day
  (docs). The 638 letters need about 3.24M tokens, about 16 days, and 30 letters do not fit in
  one 8,000-token minute. Ollama 0.40.16 is installed (server not running); this Mac has 16 GB RAM
  and 22 GB free disk. Candidates (sizes from ollama.com, 2026-12-11): `gpt-oss:20b` 14 GB,
  128K context (same family as the chosen model, but 14 GB on a 16 GB Mac risks swapping);
  `qwen3:14b` 9.3 GB, 40K context; `gemma3:12b` 8.2 GB, 128K context. Needs the owner: which
  model, and approval to download it. A one-letter timing trial would then give a measured
  run-time estimate before the dev run.
- **B-2 Published-oracle tests pending.** **Resolved 2026-12-11 by the owner's R cross-check decision (R-027.4, D-020).** The protocol says the MaxSPRT solver is unit-tested
  against Kulldorff & Silva (2017) Table 1, and ADR 0002 says the same for the IC limits against
  Norén et al. (2013). Neither paper's full text could be fetched (PubMed cookie gate; REVSTAT
  maintenance page), and numbers are not typed from memory. Current checks: exact calculation
  plus Monte Carlo (MaxSPRT type I error 0.05 at T = 2 and 10), and the Gamma limit against
  sampling and the closed-form approximation. **Needs the owner:** a copy of the two tables, or
  approval to treat the Monte Carlo checks as the oracle (a deviation entry). MGPS (SA8, and the S2
  part of SA1) is not implemented yet.

## R-025 — Gemini quota: run at 20 letters a day, 2026-12-11

Owner chose B-1 option (a): keep the free tier and run as far as each day's quota allows.

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-025.1 | Run extraction at the free-tier rate (20 requests/day for `gemini-3.6-flash`), no billing, no model switch | **stopped 2026-12-11 at the owner's request (R-026) before its first daily run; model decision pending.** Was: `infra/scripts/extract_daily.sh dev v1` runs once a day after 03:05 EST until `dev.complete`; log `data/logs/extract_daily_dev_v1.log`; 22/128 dev letters done on 2026-12-11 | (this commit) |

Notes:
- The loop only finishes the **dev** set. Freezing the prompt and starting the test set stay
  manual steps (protocol for Phase 4: no test-set letter before the frozen-prompt commit).
- At 20 a day there is no room for prompt iteration on dev without re-running dev letters, so
  v1 is likely to be frozen as is after a review of the dev results. That choice is the owner's.
- The loop runs inside this app session. If the app quits or the Mac restarts, start it again
  with the same command; state is on disk, so nothing is lost. If the Mac is asleep at 03:05,
  that day's run starts at the next wake.
- Estimated finish: dev about 2026-12-17 (106 letters left, ~17–20 a day), test set about
  26 more days after the prompt is frozen.

## R-026 — Morning status before any multi-day loop; stop the loop, 2026-12-11

Owner asked for the section D status, the measured quota numbers, every unattended decision and
blocked item, and the Phase 5 code and CI state, and said not to start the daily loop (stop it if
running) until the model is decided.

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-026.1 | Stop the daily loop | done: stopped before its first daily run; no extraction process running | (this commit) |
| R-026.2 | Report limits, overnight progress, days needed for dev and test | done (in session; numbers below) | (this commit) |

Measured (from the 429 errors and `data/staged/extract/v1/dev.jsonl`):
- 20 requests/day/model and 5 requests/min/model (free tier, `gemini-3.6-flash`). No rate-limit
  headers; no token limit was hit or reported, so none is known.
- Tokens per request: mean 5,086 total (max 8,920), of which prompt 4,734, output 319, thinking 34;
  23 requests used 116,988 tokens.
- Letters done: 22 of 128 dev (5 before the reset, 17 after); 23 requests (1 retry after a 503).
- At 20 requests/day: dev needs 106 more letters, about 6 days; the test set (510 letters) about
  26 days after the prompt is frozen.

## R-027 — Switch to Groq gpt-oss-120b; approvals; MGPS; R cross-checks; finish Phase 4, 2026-12-11

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-027.1 | Switch extraction to Groq `openai/gpt-oss-120b` (key `GROQ_API_KEY`, never printed); log as D-018 before any new run | logged (D-018 amendment) | (this commit) |
| R-027.1a | One minimal request; report requests/day, tokens/minute, tokens/day from headers; estimate time for 128 dev + 510 test letters | done: headers 1,000 requests/day and 8,000 tokens/minute; tokens/day not in headers, docs table 200K; about 3.24M tokens for 638 letters, about 16 days; 30 letters exceed 8,000 tokens in one request (`results/groq_capacity.json`) | (this commit) |
| R-027.1b | If token limits make that more than about 2 days, stop and propose a local Ollama model; no unattended switch | **triggered: stopped before any Groq extraction; Ollama proposal waiting for the owner (B-3)** | (this commit) |
| R-027.1c | Re-run the whole dev set on gpt-oss-120b; keep the 22 Gemini results only as a labeled exploratory comparison | blocked by R-027.1b (B-3); Gemini results kept untouched | |
| R-027.1d | Same rules: dev-only development, frozen prompt (hash) before any test letter, temperature 0, cache, verbatim evidence, model version recorded | pending | |
| R-027.2 | Approve U-1, U-2, U-4 to U-8; U-1 limitation note (142 letters, 22%); U-2 strict score; U-6 as D-019 before Phase 5; U-8 alarms per control as a secondary metric | done: D-018 amended, D-019 logged; strict score in `extract/evaluate.py`; limitation stated in every evaluation file; `metrics.alarms_per_control`; runner refuses to mix models in one output file (keeps the 22 Gemini letters apart) | (this commit) |
| R-027.3 | Implement MGPS so SA1 runs exactly as pre-registered (no deviation) | done: `signals/mgps.py` (two-gamma prior, ML fit, Qn, EBGM, EB05; SA8 EB05 ≥ 2, SA1 ≥ 1.5 and ≥ 3, N ≥ 3 in both, as in S2 and SA8); synthetic tests | (this commit) |
| R-027.4 | Validate MGPS against R openEBGM and MaxSPRT critical values against R Sequential, in Docker, versions recorded, shared synthetic inputs | done: agreement to ≤ 1.5e-7 on every fixed-parameter value (D-020, `results/r_crosscheck.json`); R 4.4.2, openEBGM 0.9.1, Sequential 4.3.4, image pinned by digest | (this commit) |
| R-027.5 | Run Phase 4 to completion; bring the Phase 4 summary before tagging | blocked on the model choice (B-3) | |

U-3 (pinned Gemini model) is superseded by R-027.1. The deviation number for the model switch
is an amendment to the existing D-018 row (D-018 already held the Phase 4 method choices).

## R-028 — Use local qwen3:14b (Ollama) for Phase 4, 2026-12-11

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-028.1 | Run Phase 4 extraction on `qwen3:14b` via Ollama (owner's choice from B-3); download approved with the choice | in progress: D-018 second amendment logged before any run | (this commit) |
| R-028.2 | Then (from R-027): whole dev set, dev-only prompt work, frozen prompt before any test letter, test set, evaluation, BigQuery load, Phase 4 summary before tagging | pending | |

## R-029 — Disk and memory report; D-018 confirmation; estimates, 2026-12-11

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-029.1 | List the 15 largest safe-to-free space users with sizes and purpose; delete nothing; pause any step writing > 2 GB until free space > 20 GB | done (list in session; nothing deleted). **Dev run paused by the disk guard** (`infra/scripts/extract_guarded.sh`): loading the model pushed free space from 22 GB to 18 GB at 12:10 EST | (this commit) |
| R-029.2 | Report memory users; stop nothing of other projects without asking; no other heavy jobs during extraction | done: no Docker containers running (Docker Desktop is stopped); Chrome about 5.2 GB, Claude about 2.0 GB, other about 3.2 GB; about 6 GB free or reclaimable of 16 GB, against about 12 GB needed by qwen3:14b with a 16K context | (this commit) |
| R-029.3 | Confirm in D-018: model name and digest, temperature 0 and fixed seed, owner approval with ledger ID, no test-set letter run; updated estimates from measured timing | done: D-018 second amendment made explicit (full digest, seed 20261211, R-028, no test letter) | (this commit) |

Notes:
- The background dev run and the Ollama server were stopped when the previous app session
  ended (2 of 128 dev letters done). The run is now started detached from the session by
  `infra/scripts/extract_guarded.sh dev v1`, which also stops it if free disk falls below 20 GB.
- Measured on qwen3:14b (2 letters): 159 s (two attempts) and 116 s of model time; output 7.8–8.3
  tokens/s; prompt 30–90 tokens/s. A third letter under memory pressure (Docker running, swap)
  fell to about 1 output token/s and was cut off when the server stopped.

## R-030 — Free space: other Ollama models and package caches, 2026-12-11

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-030.1 | Remove the other projects' Ollama models and the package caches from the R-029 list (items 2–7 and 10) | done: removed Ollama `llama3.1:8b`, `qwen2.5:7b-instruct`, `mistral:7b`, `llama-guard3:1b` (kept `qwen3:14b` and `nomic-embed-text`); `npm cache clean --force`; pip cache removed; `uv cache prune` (10.8 GiB; the project environment still imports). Hugging Face cache (item 8) not touched. Free space 20 GB → 48 GB | (this commit) |
| R-030.2 | Resume the dev run | running since 12:16 EST, detached, disk guard at 20 GB | |

## R-031 — Parry model check after the R-030 cleanup, 2026-12-11

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-031.1 | Re-pull `qwen2.5:7b-instruct` and `llama-guard3:1b`; compare digests with Parry's results; continue if they match, else stop, log a deviation and plan Phase 3 re-runs | done: **both match**. Recorded in Parry's `evals/results/**/run.json` (`ollama.models`, 15 current runs each, one digest each): `qwen2.5:7b-instruct` `845dbda0ea48ed749caafd9e6037047aa19acfcfd82e704d7ca97d631a0b697e`, `llama-guard3:1b` `494147e06bf99e10dbe67b63a07ac81c162f18ef3341aa3390007ac828571b3b`; re-pulled digests identical. No deviation needed. 37 current Parry runs record no digests (cannot be checked this way). `mistral:7b` and `llama3.1:8b`, also removed in R-030, are used by Parry's judge panel and were not re-pulled (not asked) | (this commit) |
| R-031.2 | Continue | Switchback dev run restarted (the previous detached run had died after letter 3 when the app closed) | |

## R-032 — Re-pull Parry's judge-panel models, 2026-12-11

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-032.1 | Re-pull `mistral:7b` and `llama3.1:8b` (removed in R-030; used by Parry's judge panel) and verify against Parry's records | done: **both match**. Recorded digests (12 current `run.json` files each, plus `datasets/judge-labels/leak-panel.json` and `evals/results/phase3-matrix/provenance-reruns.json`, all one value each): `mistral:7b` `6577803aa9a036369e481d648a2baebb381ebc6e897f2bb9a766a2aa7bfbc1cf`, `llama3.1:8b` `46e0c10c039e019119339687c3c1757cc81b9da49709a3b3924863ba87ca666e`; re-pulled digests identical. All four removed Parry models are restored. Free disk 40 → 30 GB | (this commit) |

## R-033 — Pause; diagnose rejected quotes; normalization and prompt fixes on dev only, 2026-12-11

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-033.1 | Confirm qwen2.5:7b-instruct and llama-guard3:1b also match Parry's digests | confirmed (R-031: both identical to the digests in Parry's results) | ec87771 |
| R-033.2 | Pause the dev run, keep the cache | done 2026-12-11 16:5x EST (9 of 128 dev letters, 5 rejected); cache kept | (this commit) |
| R-033.2a | Failed quotes next to the closest passage, cause classified | done: 14 failed quotes in 5 letters (the owner saw 3; 2 more were rejected before the pause): space before punctuation 4, capitalization 4, ending edited 4, ellipsis 1, omitted words 1, hallucinated 0 (`results/warning_letter_dev_quote_failures.json`) | (this commit) |
| R-033.2b | Extended normalization on both sides, exact matching, tests per case | done (normalization v2; tests for whitespace, hyphenated line breaks, smart quotes and dashes, NFKC, soft hyphen, redaction spacing; and tests that edits are still rejected) | (this commit) |
| R-033.2c | Tighter prompt; retry names the failed quote | done (prompt v2; full failed quotes in the retry note) | (this commit) |
| R-033.2d | Iterate on the first 15 dev letters until rejections < 5%; then full dev, score, freeze before any test letter | in progress | |
| R-033.3 | Log as D-020 | logged as **D-021** (D-020 was already used for the R cross-check oracle) | (this commit) |

## R-034 — Cap prompt iteration at 3 rounds; Parry digests restated, 2026-12-11

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-034.1 | At most 3 rounds on the 15-letter dev subset; if zero rejections is not reached, run the full dev set with the best version, report the dev rejection rate with a Wilson interval, and freeze the prompt hash before any test letter whatever the rate; each round's prompt version and rejection count in D-021 | done: round 1 v2 5/15, round 2 v3 8/15, round 3 v4 (+ matching v3) 2/15 rejected; v4 chosen and frozen | a081408, 8feae23, (this commit) |
| R-034.2 | Confirm `qwen2.5:7b-instruct` and `llama-guard3:1b` match Parry's recorded digests | confirmed (R-031): `845dbda0ea48…697e` and `494147e06bf9…71b3b`, re-pulled digests identical | ec87771 |

## R-035 — Round 3 may test a boundary-tolerant match; exclude the example letter, 2026-12-11

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-035.1 | If round 2 (v3) rejections are mainly sentence-boundary edits, round 3 tests a matching change instead of (or alongside) v4: ignore the case of the quote's first character only and trailing . , ; : at the quote's end, identically for quote and letter; everything else exact (no fuzzy; mid-quote changes, omitted words, ellipses still fail); tests for accepted and still-rejected cases; logged in D-021 before the round runs | superseded by R-036 (owner chose to combine it with v4) | |
| R-035.2 | The v3 worked example comes from a dev letter: exclude that letter from dev scoring (D-021); test set untouched | done: `DEV_SCORING_EXCLUSIONS` in `switchback/extract/evaluate.py`, listed in the results file. Found while doing it: the sentence is FDA's standard 21 CFR 211.100(a) charge wording and appears verbatim in 3 other dev letters and 31 of 510 test letters; raised with the owner | (this commit) |
| R-035.3 | Any worked example in the frozen prompt must be an invented sentence, checked to appear in none of the 638 letters (dev or test) | accepted; applies to every prompt version from v4 on (v3 is not eligible for freezing) | (this commit) |

## R-036 — Round 3 = prompt v4 plus the boundary matching change, 2026-12-11

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-036.1 | Round 3: v4 = v2's wording without v3's boundary rules, plus the matching change (first-character case, trailing . , ; :), with an invented example (or none) verified absent from all 638 letters; logged in D-021 with tests before round 3 runs | done: v4 has one invented example (0 hits in 638 letters), `quote_in_letter` with 19 accept/reject tests, D-021 updated | (this commit) |
| R-036.2 | After round 3, run the full dev set with the best version, report the rejection rate with a Wilson interval, and freeze the prompt hash before any test letter | done: dev rejection rate 18/127 = 14.2% (Wilson 95% 9.2–21.3%); v4 frozen, sha256 `032f01cb…6a61`, before any test letter | (this commit) |

## R-037 — Two scoring views and a separate quote-verification result, 2026-12-11

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-037.1 | Dev scoring and test evaluation report (1) end-to-end, rejected letters as empty predictions (primary) and (2) accepted letters only (secondary), each with Wilson intervals | done: top-level scores and `accepted_only` in the evaluation results file | (this commit) |
| R-037.2 | Report the quote-verification rejection rate as its own result: share of letters with altered evidence quotes, with the audit's failure types | done: `quote_verification` (Wilson 95%; failure types from `switchback/extract/quote_audit.py`, cached responses only) | (this commit) |
| R-037.3 | Add this to the D-021 evaluation plan before freezing v4's hash | done: D-021 updated in this commit; v4 not yet frozen | (this commit) |

## R-038 — Start the test run on frozen v4, 2026-12-11

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-038.1 | Start the 510-letter test run on frozen prompt v4 | started 2026-12-11 22:41 EST (detached, disk guard with pause/resume); prompt sha256 `032f01cb…6a61`, `qwen3:14b@bdbd181c33f2`, matching v3 recorded on every line | (this commit) |

## R-039 — Keep the frozen prompt and run; evaluation plan in D-021, 2026-12-12

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-039.1 | Do not change the prompt or the run; add the two reporting views and the quote-verification result to the D-021 evaluation plan before any test-set result is examined | already logged in D-021 at 83e1e42, before the freeze (6fac8c3) and the test run (0475611); order and the start-up check disclosed in D-021; prompt and run unchanged | (this commit) |

## R-040 — Cut-off answers handled by the ADR 0006 invalid-output rule, 2026-12-12

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-040.1 | Apply the ADR rule to cut-off model answers (one retry, then rejected as an empty prediction) and resume the test run | done in code with tests; logged in D-021; test run resumes from letter 194 after CI | (this commit) |

## R-041 — Unattended run: finish the test run, evaluate, load, docs, Phase 4 summary, 2026-12-12

Owner away about 6–8 hours. Rules: never wait; reversible choices are recorded here as "decided unattended - pending owner review"; STOP on anything irreversible or protocol-changing (cloud deletions, billing, history rewrites, force-push, pre-registered rules, the frozen v4 prompt or model, Phase 5 on real outcome data). Machine kept light while the run goes (no Ollama work beyond the run, no Docker, no heavy CPU). No phase-4 tag.

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-041.A | Re-read CLAUDE.md, requests.md, deviations.md; caffeinate tied to the run; disk guard 20 GB; small commits, CI green | done 10:10: run alive at 216/510; caffeinate tied to the extraction process and (added 10:12) to the guard script | |
| R-041.B1 | Watch the run; only existing logged rules on errors; operational restarts only, logged | done: no stop after the 09:41 resume; three disk-guard pauses of ~31 s (swap); finished 16:04, 510/510 | |
| R-041.B2 | Light work: ADR 0006, data-catalog Phase 4, evaluation-method write-up, evaluation tests on synthetic inputs | done: ADR 0006 Amendment 2; catalog Phase 4 section; `docs/warning-letter-evaluation.md`; cut-off answer counts added to `quote_verification` (requested in R-041.C) with synthetic tests for both views and the counts | (this commit) |
| R-041.C | After the run: evaluate per D-021 (test and dev, same format, cut-off count) to `results/warning_letter_extraction_eval.json`; BigQuery load + `make models`, all assertions pass; docs; Phase 4 summary; no tag | done: audit fix first (D-022, U-9); evaluations b03039b, 8628c57; load + models 364c95d (84 assertions); extract tag 3431b5a (3 assertions, U-10); docs and summary in this commit; not tagged. Decided unattended, pending owner review: U-9 to U-13 (status at the top) | 02e121a, b03039b, 8628c57, 364c95d, 3431b5a, (this commit) |
| R-041.D | If time remains: MGPS for SA1 and R cross-checks (synthetic only) | already done earlier (D-020, R-027.3/4; `results/r_crosscheck.json`); re-check only if time remains and Docker is allowed (after the run) | |
| R-041.E | Status at the top of this file and in the final message | done | (this commit) |

## R-042 — Throughput check during the test run, 2026-12-12

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-042.1 | Diagnose the apparent slowdown (letters/hour since 09:41, disk and guard pauses, sleep, Ollama activity); free clearly safe space only if the guard is the cause; corrected finish time | checked 16:03: no slowdown. The "217" figure was the 10:12 snapshot; the run was at 509/510 at 16:04. Since the 09:41:52 resume, letters per clock hour (rebuilt from each answer's Ollama `total_duration`, which puts the end at 16:00 vs 16:03 on the clock): 14 (09:41–10:00), 52, 50, 51, 48, 52, 48. Disk guard: three pauses of about 31 s each (10:04, 10:50, 12:36), each from macOS swap growth (15.4–16.7 GB) and each resumed at 31–32 GB free; 21 GB free at 16:03. No sleep since Dec 11 16:26 (`kern.sleeptime`); llama-server at 311% CPU. Guard not the cause, so nothing deleted | (this commit) |

## R-043 — Phase 4 approved; tag phase-4, 2026-12-12

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-043.1 | "Approve and tag": approve the Phase 4 summary and the unattended decisions U-9 to U-13; release commit and tag `phase-4` | done | (this commit), tag `phase-4` |

## R-044 — Phase 5: historical backtest under protocol-v1, 2026-12-12

Owner instruction (summary; full text in the session): before any real outcome data, re-read protocol, deviations and ledger; map every pre-registered metric and sensitivity analysis to the function computing it; run the synthetic suite; tag `analysis-v1` and push it before any real-data run. Required: primary metrics (hit rate, median lead time with bootstrap CI, false alarms on controls with alarms per control secondary, multiplicity as pre-registered); recovered (684) vs current (377) sets; firm-level vs per-name (SA12); API-equivalent vs dedup (SA11); with/without the 37 too-long events and the 22 directly affected; insufficient-data count for the 383 events without FAERS series; S5 with and without inspections; SA1 with MGPS; every other SA; publicity confounder (SA3); for each SA whether any conclusion changes. Run once on real data; bugs found after results get a deviation and both pre- and post-fix results; never change thresholds, windows, metrics or event sets because of results; report nulls plainly. Outputs: `docs/backtest-results.md`, per-event timelines, tables, numbers trace, failed steps, README, CHANGELOG. Stop with the Phase 5 summary; no phase-5 tag until reviewed.

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-044.1 | Re-read protocol, D-001–D-022, ledger; map metrics and SAs to code; synthetic suite; tag `analysis-v1` before any real-data run | done: map in `docs/backtest-analysis-map.md` (from `backtest/plan.py`, `design.py`); clarifications D-023; every query validated by BigQuery dry run and S1 run end to end on a synthetic series (`results/backtest_dry_run.json`); full synthetic suite green; tag `analysis-v1` on this commit, pushed before the run | (this commit), tag `analysis-v1` |
| R-044.2 | SA3(b): ingest FDA drug safety communications only (option A); commit the ingredient-matching rule for DSC titles with tests and example matches/non-matches before `analysis-v1`; report DSC coverage by year 2012–2024; limitation: press announcements and general media are not captured, so SA3(b) is a partial publicity control | done: rule `backtest/dsc_match.py`, tests `tests/unit/test_dsc.py`, examples in `docs/dsc-matching-rule.md`; 189 DSCs 2012–2024 with counts per year in `results/dsc_coverage.json`; matches `results/dsc_ingredient_matches.json`; 2012–2019 via the Wayback captures FDA's index links (D-023); limitation recorded in D-023 and to be repeated in the results write-up | (this commit) |
| R-044.3 | Run analysis-v1 once on real data; results with commit, tag, snapshot dates, seeds | done: `analysis-v1` stopped without results (D-024); `analysis-v1.1` run once, 2026-12-13 01:16–02:09 UTC, exit 0; `results/backtest/` stamped with commit 0d9ddb1, clean tree, tag, snapshot 2026-12-09, seeds | (results commit) |
| R-044.4 | Outputs and Phase 5 summary; no phase-5 tag | done: write-up, tables, event index, charts, numbers trace, README, CHANGELOG draft, failed steps; summary in the session and at the top of this file; not tagged | (this commit) |

## R-045 — Review of D-023: SA13, firm-resolution check, S4 and DSC wording, 2026-12-12

Owner instruction: act as soon as the run exits and before opening or summarizing any results. (1) Record in the ledger and a new D-entry, committed before any results are read, a new pre-specified sensitivity analysis: S5 restricted to drug-quality (CGMP) warning letters (the 638 in-scope letters) plus OAI inspections; run it after committing, and report whether any conclusion changes. (2) Confirm whether S5 applies the same firm-resolution rule to events and controls; if events can be unresolved while controls cannot, report S5 also restricted to events with resolved firms. (3) Limitation: S4 treats a product with no sales as share 0, so market exits for business reasons can look like share drops, for events and controls alike. (4) Word the DSC precision claim carefully: 2012–2019 pages came from Wayback copies linked from FDA's index, with no independent count to verify coverage.

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-045.1 | SA13 recorded and committed before any result is read; run it; report conclusion changes | done: D-025 committed before any result (f6596a0); run in `analysis-v1.1`; no conclusion changes (composite Δ −1.0, same decision) | f6596a0 |
| R-045.2 | Firm-resolution rule for events vs controls; SA14 if they differ | answered from the code without results: events need step-8 resolution (96 of 684 primary events are not resolved), controls are drawn only from resolved SDUD firms, so only events can be unresolved; SA14 added (D-025) | (this commit) |
| R-045.3 | S4 share-0 market-exit limitation | done (`docs/backtest-results.md`, Limitations) | (this commit) |
| R-045.4 | Careful DSC coverage wording | done (`docs/backtest-results.md`, Limitations) | (this commit) |

## R-046 — "Stop and fix": stop the stalled analysis-v1 run, fix S3b speed, 2026-12-13

Owner instruction: "Stop and fix", answering the proposal to stop the `analysis-v1` run (stalled in the S3b MaxSPRT critical value, about 3,000 h by extrapolation), log the bug as a deviation before any result, fix it with the same numbers, fold SA13/SA14 into the rerun, tag `analysis-v1.1` and run once from the cached inputs.

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-046.1 | Stop the run | done 01:12 UTC; no results file written | |
| R-046.2 | Log the bug and the new analyses before any result | done: D-024 (bug), D-025 (SA13, SA14) | (this commit) |
| R-046.3 | Fix, test, tag `analysis-v1.1`, run once | done: CI green on 0d9ddb1, tag `analysis-v1.1`; run 01:16–02:09 UTC, exit 0, completion marker; results committed | 0d9ddb1, tag `analysis-v1.1`, (results commit) |

## R-047 — Unattended run (about 12 hours): finish Phase 5, then start Phase 6, 2026-12-13

Owner instruction (summary; full text in the session). **A. Rules:** re-read CLAUDE.md, requests, deviations, protocol now and after any compaction; never wait for an answer; take the most reasonable reversible option and record it here as "decided unattended - pending owner review"; STOP on anything irreversible or protocol-changing (deleting cloud resources, billing, history rewrites, force-push, changing any threshold/window/metric/seed/event set, or re-running the backtest because of what results show), record it as blocked and do other allowed work; keep the Mac awake, disk guard 20 GB; small commits, CI green; no phase-5 or phase-6 tag; standing rules. **B. Finish Phase 5:** let the run finish (operational fixes only; a real bug gets a deviation, before- and after-fix results kept; a logic-changing fix is blocked); confirm the drug-quality letter count SA13 read vs 638; write `docs/backtest-results.md` (primary metrics with uncertainty and Holm-adjusted p-values; every sensitivity analysis with "does any conclusion change?"; robustness table robust / fragile / not supported; limitations; null results stated plainly; real manufacturers only with factual public records, signals for review); timelines, tables, numbers trace, README, CHANGELOG draft, failed-steps table; Phase 5 summary; no tag. **C. If time remains, Phase 6 (synthetic only):** commit `docs/simulation-plan.md` frozen with a hash before any Monte Carlo run; then build the Synthea + dispensing simulator and behavioral signal methods with unit tests, sized for the machine and the sandbox; Monte Carlo only after the plan is committed; report where methods fail; no tag. **D. When back:** short status at the top of this file and in the final message.

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-047.A | Rules for working unattended | done: docs re-read at start and after the compaction; keep-awake on during runs; disk guard 20 GB never tripped (33 GB free at the end); small commits pushed, CI green; no phase-5 or phase-6 tag | |
| R-047.B1 | Let the run finish; operational fixes only | done: exit 0 at 02:09 UTC, no restart or fix needed | (results commit) |
| R-047.B2 | SA13 drug-quality letter count vs 638 | done: 638 read, as expected (`results/backtest/primary.json`, `required.sa13_s5_drug_quality_letters_oai`) | |
| R-047.B3 | `docs/backtest-results.md` | done: primary, required and other sensitivity analyses each with a conclusion check, robustness table, limitations; D-026 found while reading the results (decided unattended: logged, not fixed, blocked) | (this commit) |
| R-047.B4 | Timelines, tables, numbers trace, README, CHANGELOG, failed steps | done: 684 charts from the run; generated tables and linked event index (`infra/audit/backtest_report.py`); numbers trace; README status; CHANGELOG draft; `docs/phase-5-failed-steps.md` | (this commit) |
| R-047.B5 | Phase 5 summary, no tag | done: status block at the top of this file and in the final message | (this commit) |
| R-047.C1 | `docs/simulation-plan.md` committed and frozen by hash before any Monte Carlo run | done: version 1, SHA-256 `ec798acbd794693381e1bb18d47164a97d4577bb3f931359f53e1635e9908dc0` (`docs/simulation-plan.sha256`); the runner refuses a different hash | (this commit) |
| R-047.C2 | Synthea + dispensing simulator + behavioral signal methods with unit tests | done: Synthea 10,000 people (`sim/synthea/VERSION`); `switchback/simulate/` (config, population, dispensing, signals (a)–(f), tables, names, runner, evaluate); CLI `switchback simulate names|cohort|timing|grid` and `switchback evaluate`; 16 unit tests on synthetic data; D-027 logged before any replicate | (this commit) |
| R-047.C3 | Monte Carlo evaluation after the plan; failure regions | done: 2,700 replicates; `results/simulation/v1/evaluation.json` (clean tree after D-029); post-hoc diagnostics (D-030, blocked); `docs/simulation-results.md` with failure regions, where methods fail, robustness and limitations | 674f05c, 67d19c2, ea84b20, 2f07163 |
| R-047.D | Status at the top of this file and in the final message | done | (this commit) |

**Decided unattended - pending owner review (R-047):**

- **U-14:** S1–S3 results are read as descriptive only (16 assessable events, below the protocol's 20-event minimum for inference); written that way in `docs/backtest-results.md`.
- **U-15:** D-026 (S4 share lookup by `firm_id`) logged and **not fixed**; one post-hoc diagnostic (`results/backtest_s4_share_coverage.json`) only. Blocked pending owner review.
- **U-16:** per-event results are an event index with FDA source links (`docs/backtest-event-index.md`) next to the 684 timeline charts from the run; the SVGs were not regenerated.
- **U-17:** the S5 control-exclusion construction (controls can fire S5 only through OAI inspections) is written as a limitation, not logged as a deviation.
- **U-18:** simulation plan sizing: Synthea 10,000 people; 2,700 replicates; Cox (method c) on the first 20 replicates per scenario.
- **U-19:** downloaded the official Synthea release jar from GitHub (no account, no cost); version and hash in `sim/synthea/VERSION`.
- **U-20:** deleted the large Synthea CSVs the simulator does not read (own, regenerable local output; 5.4 GB to 199 MB). No cloud resource touched.
- **U-21:** added the `lifelines` dependency (Cox model; brings pandas and matplotlib updates).
- **U-22:** D-027 as a whole: 2 molecules (8 cells) under the plan's 100-member rule; M4 renamed "Pellwick Labs" under the plan's name check; CUSUM grid to 1,000; MaxSPRT critical values interpolated in log length; window placement for the start offset; empirical Bayes prior-variance floor (found by a unit test before any replicate).
- **U-23:** plan Section 6 timing rule read as total single-process seconds over the grid (the stricter reading); see the timing results file.
- **U-24:** D-028 evaluation definitions (distinct alarming cells as the primary false-alarm count, alarm weeks also reported; 8-cell denominators; pooled no-defect summary).

## R-048 — Unattended overnight run: Phase 5 additions and tag, Phase 6 plan v2, Phase 7, Phase 8 prep, 2026-12-13

Owner instruction (summary; full text in the session). **A. Rules:** as R-047 (re-read docs; never
wait; reversible choices recorded as "decided unattended - pending owner review"; stop on anything
irreversible or protocol-changing; caffeinate tied to jobs, disk guard 20 GB, one heavy job at a
time; small meaningful commits, CI green; standing rules). **B. Phase 5:** D-026 as a bug found
after results, registered S4 primary plus a labelled post-hoc corrected S4; S5 structural advantage
stated plus a post-hoc asymmetry-free comparison, S5 not presented as validated; lead time stated as
conditional on the 98 hits; update docs; tag `phase-5` if CI green and all done. **C. Phase 6:**
diagnose D-030; `docs/simulation-plan-v2.md` committed and hashed before any v2 replicate (fix,
family-wise false-alarm failure rule at 20%, Cox replicates for ±10-point intervals, v1 archived);
run v2; results v2 with v1 comparison; U-table; no tag. **D. Phase 7** (synthetic only, no tag):
recall-response CLI + API, FHIR R4 bundle, CDS Hooks service, outreach drafts with the approved
local model only after v2. **E. Phase 8 prep** (no deploy, no tag): Next.js scaffold, export
script, Backtest and Signal Lab pages from exported JSON, CI. **F.** Status at the top of this file
and in the final message.

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-048.B1 | D-026 post-hoc corrected S4 | done: registered S4 primary; variants (a) minimal and (b) labeler lookup; composite decision unchanged in both (D-031) | 54de17d, 5f0a25a |
| R-048.B2 | S5 structural advantage; asymmetry-free post-hoc S5 | done: OAI-only and letter-eligible-events comparisons; S5 not validated | 54de17d, 69296d5 |
| R-048.B3 | Lead time conditional on the 98 hits | done: stated in summary, primary results, robustness table, README | (this commit) |
| R-048.B4 | Docs, then tag `phase-5` if CI green | done: CI green on 086de07; annotated tag `phase-5` on 086de07 pushed | 086de07 |
| R-048.C1 | Diagnose D-030 | done: simulator bug (cold start), evidence in `results/simulation/v1/d030_diagnosis.json` | e746acf, 5357d6d |
| R-048.C2 | `docs/simulation-plan-v2.md` committed and hashed before any v2 replicate | done: SHA-256 `7039c796…1917c302f` (D-032) | 63df630 |
| R-048.C3 | Run v2, results v2 with v1 comparison, Phase 6 summary; no tag | done: 4,500 replicates (exit 0); `results/simulation/v2/`; `docs/simulation-results.md` v2 with v1 comparison; no tag | c47bdb1, 1b7500f, (docs commit) |
| R-048.C4 | Table of unattended decisions with recommendations | done: U-14 to U-38 table below | 0315218 |
| R-048.D1 | Recall response CLI + API, tests | done: `switchback recall`, `POST /recall-response`, unit and end-to-end tests; demo 1,132 members, 45 pharmacies | 72b2753, 34e0713 |
| R-048.D2 | Synthetic FHIR R4 bundle; HAPI after v2 | done: bundle and structure tests; HAPI FHIR 9.0.0 in local Docker after v2: `$validate` found 61 non-UUID `urn:uuid` fullUrls (D-035, fixed); rerun 0 errors, 20 warnings (NDC code system unknown to the server), 61/61 created, 40/40 references resolve (`results/recall/fhir_hapi_roundtrip.json`); container removed | f39e560, e940000, 4fadef7, a76e0d3 |
| R-048.D3 | CDS Hooks service with tests; public sandbox only without login | done: discovery and cards with tests; sandbox not tested (needs a public URL, U-34) | 72b2753 |
| R-048.D4 | Outreach drafts, local model after v2, guardrails, readability, D-entry | done: templates with guardrails and readability; `qwen3:14b` English drafts after v2: 8/8 pass guardrails, FK grade 8.1–12.7 vs templates 10.0–10.2 (not more readable); all pending human approval (D-034, `results/recall/llm_drafts.json`) | 400e6d4, 92ed5ea, aa00033, 146ce8f |
| R-048.E1–E4 | Site scaffold, export script with tests, Backtest and Signal Lab pages from JSON, CI | done: lint, format and build in CI; not deployed | e1e099f, 76e8f73 |

### Decided unattended - pending owner review (R-047 and R-048): summary table (R-048.C4)

| ID | Decision | Why | Recommendation |
|---|---|---|---|
| U-14 | S1–S3 read as descriptive only (16 assessable events) | Protocol's 20-event minimum for inference | Keep |
| U-15 | D-026 logged, not fixed during R-047 | Fix changes logic after results | Superseded by R-048.B1: keep the registered S4 primary, post-hoc corrected S4 reported (D-031) |
| U-16 | Event index with FDA links next to the 684 timeline charts | Charts from the run were kept as computed | Keep |
| U-17 | S5 control-exclusion construction written as a limitation | No rule was changed | Keep; now quantified by the post-hoc S5 comparisons (D-031) |
| U-18 | Simulation sizing: Synthea 10,000; 2,700 replicates; Cox on 20 per scenario | Machine and time budget | Superseded by plan v2 (100 replicates everywhere, Cox on all) |
| U-19 | Official Synthea release jar from GitHub, hash recorded | No account, no cost | Keep |
| U-20 | Deleted Synthea CSVs the simulator does not read (local, regenerable) | Disk guard | Keep |
| U-21 | Added `lifelines` | Plan method (c) | Keep |
| U-22 | D-027 set-up details (2 molecules, "Pellwick Labs", CUSUM grid, MaxSPRT interpolation, EB prior floor) | Plan rules applied before any replicate | Keep; a larger Synthea population would allow more molecules |
| U-23 | Timing rule read as total single-process seconds | Stricter reading | Keep |
| U-24 | D-028 false-alarm definitions (distinct cells primary, alarm weeks also reported) | Avoid counting one episode many times | Keep |
| U-25 | Corrected S4 = labeler-code lookup (protocol step 8); the minimal "no series → not assessable" fix reported too | Two defensible corrections; showing both shows the conclusion does not hinge on the choice | Keep both; pre-specify the labeler-level S4 for any future data |
| U-26 | Asymmetry-free S5: OAI-only for both groups, and events whose firm could have been a control | The owner's example (eligible firms) plus the only route open to both groups | Keep |
| U-27 | Tag `phase-5` placed on the docs commit 086de07 (CI green), not on a separate `chore(release)` commit | That commit completed every R-048.B item | Accept, or re-tag on a release commit (needs your approval: moving a pushed tag) |
| U-28 | D-030 classified as a simulator bug; fix = 52-week unobserved warm-up in which nobody leaves therapy; no concurrent comparator | Diagnosis shows a cold start; the owner's rule says comparator only if intended behavior | Keep; consider a concurrent comparator for (d)/(e) as a separate, pre-registered method |
| U-29 | Plan v2: 100 replicates in every scenario, Cox on all of them, same seed scheme | Wilson half-width ≤ 9.6 points | Keep |
| U-30 | v1 results moved to `results/simulation/v1/` with `git mv`; doc paths updated (frozen plan v1 file untouched) | "v1 archived" | Keep |
| U-31 | Added `fastapi` and `uvicorn` | CDS Hooks and recall API (stack names FastAPI) | Keep |
| U-32 | New package `switchback/recall/` (not in the CLAUDE.md layout) | Recall response is its own concern | Keep; add to the layout |
| U-33 | Synthetic NDC labeler codes 99901–99904, checked absent from the NDC directory and SDUD; TE code "AB" read from the Orange Book for the molecule | Synthetic NDCs must never look like real products | Keep |
| U-34 | CDS Hooks service on `order-select` (there is no standard dispense hook); public sandbox not tested | The sandbox needs a public URL to the service; no tunnel or deploy in this run | Test after the Hugging Face Space deploy (Phase 8) |
| U-35 | Outreach templates in en, es, zh, vi written in-house and flagged for review by fluent speakers; readability reported for English only | Readability formulas are English-only | Have fluent reviewers check es/zh/vi before any use |
| U-36 | Site uses the Phase 0 design tokens; light/dark toggle; routes Home, Backtest, Signal Lab, Recall response, Methods, Data sources, Responsible use, About | The master prompt's design text is not stored in the repo | Review routes and visual design |
| U-37 | Site export carries aggregates only (no per-event or per-firm rows) | Lowest risk for real-firm content | Add the event index (FDA-linked) later if wanted |
| U-38 | Stockout marker fixed (D-033), found by the v2 timing step before any v2 replicate | Implementation bug; v1 draws verified identical | Keep |
| U-39 | Templates stay the default outreach text; model drafts are an option, still human-approved | Model drafts passed guardrails but were not more readable (FK 8.1–12.7 vs 10.0–10.2) | Keep templates as default |
| U-40 | HAPI round trip on the official `hapiproject/hapi:latest` image (9.0.0, digest `sha256:08afec00…`), bound to 127.0.0.1, collection re-packed as a transaction; container removed after | Stack names HAPI in Docker; local only, no cost | Keep; pin the digest in a compose file for Phase 9 |
| U-41 | D-035 fix: fullUrl = UUID v5 of `type/id`; readable synthetic id kept in `resource.id`; one-line generated narratives added | Smallest fix that makes the bundle valid and stable across runs | Keep |

## R-049 — Review of R-048; tag phases 6 and 7; start Phase 8 deploy, 2026-12-13

Owner reviewed the R-048 morning status. Decisions: approve U-14 to U-41 as recorded, with
specifics for U-27, U-35 and U-34; no plan v3; tag phase-6 and phase-7; then Phase 8 (all pages,
Vercel production on `main`, CDS Hooks demo on a Hugging Face Space with `HF_TOKEN` never
printed, sandbox test, Looker Studio click-steps, Playwright and Lighthouse on production,
`gh repo edit --homepage`, README link and badge); stop with the Phase 8 summary before tagging.

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-049.1 | Approve U-14 to U-41 as recorded | done: approved by owner | e92cf5b |
| R-049.1a | U-27: leave `phase-5` tag where it is; note it in the CHANGELOG | done: tag untouched; note under phase-5 in CHANGELOG | cdd83e8 |
| R-049.1b | U-35: label non-English templates "unreviewed translation - demo only, not for member use" in code, docs and site | done: queue-item field and bracketed first line of every es/zh/vi draft (test), demo rerun, recall page and responsible-use doc | cc3d232, 4ac7506, cdd83e8, 0e1772b |
| R-049.1c | U-34: CDS Hooks sandbox test in Phase 8 once the HF Space is live | done on the Vercel service instead (HF needs a paid plan; owner chose Vercel): public sandbox discovered the service; Rx View metformin 500 mg → 1 card, amlodipine 5 mg → none; pass | 47f1936, d30bf18, 63eb3fe |
| R-049.2 | Phase 6: no plan v3; v2 is the finding; finalize simulation-results (v1 vs v2), README, CHANGELOG; tag `phase-6` | done: final statement in `docs/simulation-results.md`, README, CHANGELOG `## phase-6`; tagged | (this commit), tag `phase-6` |
| R-049.3 | Phase 7: finish, document recall drill, FHIR round trip (D-035), outreach finding; tag `phase-7` noting sandbox test in Phase 8 | done: `docs/recall-response.md`, wrong-hook test added, README, CHANGELOG `## phase-7`; tagged with the sandbox note | (this commit), tag `phase-7` |
| R-049.4a | Finish all site pages from exported JSON; synthetic labeled; real firms only with public records | done: 8 pages; headlines computed from JSON; synthetic caveats on every synthetic page; site names no real firm (aggregates only) | e50a3d8, 720e861, 1d6259c, 605fa4f |
| R-049.4b | Deploy site to Vercel (production on main) and CDS Hooks demo to a Hugging Face Space; sandbox test | done with one change: site https://switchback-signals.vercel.app (Git, production on `main`); CDS Hooks on Vercel https://switchback-cds-hooks.vercel.app because HF Docker Spaces returned 402 (paid plan); owner approved Vercel (D-036, ADR 0007) | e00dad1, e9c930e, da3db3d |
| R-049.4c | Looker Studio click-steps | done: `docs/looker-studio.md`; **USER ACTION**: build and share the report, send the link | (this commit) |
| R-049.4d | Playwright on production (pages, mobile/desktop, light/dark, no console errors); Lighthouse ≥ 90 | done: Playwright 44/44; Lighthouse 100/100/100/100 on all 8 pages, mobile and desktop (after D-037) | 6755a43, 3baa26d |
| R-049.4e | `gh repo edit --homepage`; live-site link and badge at README top | done: homepage set; live-site and CI badges, live links | (this commit) |
| R-049.4f | Stop with the Phase 8 summary before tagging `phase-8` | done: stopped; no `phase-8` tag | (this commit) |

### Decided during R-049 without asking - pending owner review

| ID | Decision | Why | Recommendation |
|---|---|---|---|
| U-42 | CDS service answers RxNorm-coded orders for the two demo molecules (861007, 197361) with an info card that says it covers no real product | The public sandbox sends RxNorm, never our synthetic NDCs; without this no card could appear | Keep |
| U-43 | Vercel projects `switchback-signals` (site) and `switchback-cds-hooks` (service) | Short, descriptive `*.vercel.app` names | Keep, or add a custom domain later |
| U-44 | Site builds skipped when `site/` is unchanged (Vercel ignore command) | Docs and data commits do not need a site build | Keep |
| U-45 | "Lighthouse ≥ 90" read as every category on every page, mobile and desktop, one cold run each | Strictest simple reading | Keep |
| U-46 | Added `@playwright/test` and `lighthouse` (site dev dependencies); production checks run manually, not in CI | CI should not depend on the live site | Keep; add a scheduled check in Phase 9 if wanted |
| U-47 | Routes renamed: `/recall-response/` → `/recall-drill/`; `/data-sources/` merged into `/methods/` (Methods & data) | Matches the page list in R-049; the old routes were never deployed | Keep |
| U-48 | Looker report on factual public records only (timeline + firm name + FDA link), owner's credentials, link sharing | Rule: real manufacturers only with factual public records | Keep |
| U-49 | `huggingface_hub` added for the Space attempt, then removed when the Space was not possible | No unused dependency | Keep |

## R-050 — Wait for Looker; exact click-steps; live vs extract; runbook refresh step, 2026-12-13

Owner: hold the `phase-8` tag until the Looker Studio report exists. Give exact click-steps
(project, dataset, tables: public-data marts only, no synthetic member data; 3–4 charts with
fields; sharing setting), say whether to use a live BigQuery connection or Looker Studio's
"Extract data" connector given sandbox expiry, and add the refresh step to `docs/runbook.md`.

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-050.1 | Wait for Looker before tagging `phase-8` | in progress: no tag; waiting for the owner's report link | |
| R-050.2 | Exact click-steps: project, dataset, tables, 3–4 charts with fields, sharing | done: `docs/looker-studio.md` (`switchback-sbx-12012012`, `sb_marts.mart_regulatory_timeline` + `dim_firm`; scorecards, time series, recalls by reason and class, linked records table; anyone with the link can view) | (this commit) |
| R-050.3 | Live connection or Extract data | done: Extract data, auto update off, refreshed by hand after a rebuild (survives expiry, no per-viewer quota, dated snapshot) | (this commit) |
| R-050.4 | Refresh step in `docs/runbook.md` | done: "Looker Studio report refresh" section; rebuild steps corrected (`resolve-firms`, `make models` now implemented) | (this commit) |

Note: the earliest expiry the owner cited (2027-02-07) is the `raw_*` inputs; `sb_marts`, which the
report reads, expires 2027-02-10 (checked 2026-12-13).

## R-051 — Continue the project; scheduled refresh through WIF, 2026-12-20

Owner: "continue working on the project". Asked how the Phase 9 refresh should work; owner chose
"Set up WIF" (identity pool, provider limited to the repository, service account; weekly
workflow). The `phase-8` tag stays held for the Looker link (R-050.1).

| ID | Instruction | Status | Commit |
|---|---|---|---|
| R-051.1 | Scheduled refresh with WIF | done, read-only after D-038: `refresh.yml` weekly, `switchback refresh-check`, `infra/wif/setup.sh`; manual run green | 9088f9f, 4715f34 |
| R-051.2 | README: pitch, live site, GIF, architecture, stack, data sources, backtest, synthetic evaluation, recall drill, responsible use, limitations, reproduce in 3 commands, roadmap | done | (README and GIF commits) |
| R-051.3 | `docs/blog-post.md` (measured facts only) | done | (this commit) |
| R-051.4 | `docs/interview-guide.md` (2-minute demo, architecture, 10 questions) | done | (this commit) |
| R-051.5 | Tag `v1.0.0` and GitHub release | waiting: needs `phase-8` first and the owner's go-ahead | |

Decided without asking, pending owner review:

| ID | Decision | Why | Recommendation |
|---|---|---|---|
| U-50 | The scheduled job is a read-only expiry warning and freshness report, not a data reload | Two sources are manual downloads and firm resolution reads local staged files; the sandbox refused expiry extension (D-038) | Keep |
| U-51 | WIF resources: pool `github`, provider `switchback-repo` (repository id + `refs/heads/main`), service account `switchback-refresh`, custom role id `switchbackKeepAlive` (title "Switchback refresh check"; ids cannot be renamed) with `datasets.get`, `tables.list`, `tables.get`; repository variables `WIF_PROVIDER`, `WIF_SERVICE_ACCOUNT`, `GCP_PROJECT_ID` | Least privilege; no key, no secret | Keep |
