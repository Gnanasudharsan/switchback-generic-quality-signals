# Phase 5 failed steps

Every step that failed or had to be redone in Phase 5, with its effect on data and results.

| # | Step | What went wrong | Effect on data or results | Fix |
|---|---|---|---|---|
| 1 | SA3(b) source | No FDA press-announcement or drug-safety-communication source had been ingested | None (found before analysis-v1) | Owner chose DSCs only (R-044.2); 189 DSCs 2012–2024 ingested; press announcements and media not captured (D-023) |
| 2 | DSC archive pages | www.fda.gov answers 404 for the pre-2020 year pages its own index links to | None | Read from the Wayback Machine captures that FDA's link leads to, capture times recorded (D-023) |
| 3 | DSC matching rule, first pass | "non-aspirin NSAIDs" matched aspirin | None (found by reading every matched title, before analysis-v1) | Rule excludes a name directly after "non-"; test added |
| 4 | Synthetic null study (test) | The planted null study reported an early signal: 60 events shared 20 firms, so firm-level S5 actions planted for one event counted for its firm-mates | None (test design, not pipeline) | One firm per event, 20 bootstrap clusters kept; the shared-firm behavior is real S5 behavior and is noted in the limitations |
| 5 | Exact permutation test (test) | Expected p = 0.5 for a design where every relabeling gives the same absolute Delta (true p = 1) | None | Replaced with a design whose exact p is 0.25 |
| 6 | S1 dry run | BigQuery ML returns `week_start` as TIMESTAMP; `as_date` would have failed on it and on its cached text | None (synthetic series, before analysis-v1) | `as_date` accepts timestamps and ISO text; test added (D-023) |
| 7 | Commit ordering | `git stash pop` stopped on two result files regenerated on a clean tree | None (all work restored; the stash held only the superseded copies) | Stash dropped after the suite passed |
| 8 | `analysis-v1` real-data run (2026-12-12 22:38 UTC) | After the MGPS step (22:50) the per-unit signal step did not finish in more than 2 h: the exact S3b MaxSPRT critical value grew roughly with the cube of the expected count (about 3,000 h estimated for the primary build) | None: stopped 01:12 UTC on 2026-12-13 before any result was computed or written | Same computation vectorized (identical to 12 decimals), S1 detections reused from the cache; D-024; rerun once as `analysis-v1.1` |
| 9 | First run watcher | Printed a `status` key that `progress.json` does not have | None | Watcher reports the exit line, last step name, completion marker and error lines only |
| 10 | S4 product identification (found while reading the `analysis-v1.1` results) | S4 looks up the product's SDUD share by the event firm's id; 380 of 684 events have no share series under that id (all 96 unresolved events and 284 resolved ones), get share 0 in every quarter, cannot fire, and still count as assessable | S4 and the composite biased against events; size unknown | Not fixed (changes analysis logic after results): D-026, blocked pending owner review; post-hoc counts in `results/backtest_s4_share_coverage.json` |
| 11 | Timeline charts | The run's SVG charts name the recalling firm but carry no link to the FDA record | None on numbers | Linked event index generated from the results (`docs/backtest-event-index.md`), charts unchanged |
