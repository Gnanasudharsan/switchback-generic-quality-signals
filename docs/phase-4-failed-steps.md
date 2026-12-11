# Phase 4 — every failed step

This file lists every step in Phase 4 (and the Phase 5 code written during the same unattended
run) that failed. That covers non-zero exits, wrong results, blocked runs, and my own mistakes.
Started 2026-12-11 during the unattended run (R-024); it stays open until the Phase 4 release.

| # | Step (command) | Cause | Effect on data or commits | Fix |
|---|---|---|---|---|
| 1 | CFR charge parser, first version (`switchback/extract/cfr.py`) | After a list such as "(21 CFR 211.22 and 21 CFR 211.192)", the second "21 CFR" was parsed again as a separate citation | None: caught by unit tests before the mapping commit (bed7d0c) | Track consumed positions; restart list continuation at each citation start; accept "(see" as a charge opener |
| 2 | Lint and type checks on the new extract and signals code | RUF028 (`# fmt: skip` inside an expression), E501, RUF001/RUF002 (non-breaking space and en dash in strings), N818 (exception names), S311/S603/S607/S608, mypy no-any-return and missing scipy stubs | None (pre-commit) | Code fixes; `noqa` only on seeded sampling and fixed subprocess arguments; S608 per-file ignore for `signals/arima.py` with identifier validation; mypy override for scipy |
| 3 | Gemini model probes | The API silently served a different model: `gemini-3.7-flash` came back as 3.8, `gemini-3.5-flash` as 3.6; `gemini-2.5-flash` is closed to new users; 3.8 answered 503 "high demand" | None: no extraction used a redirected model | Model pinned to `gemini-3.6-flash`; every response's `modelVersion` is checked and a mismatch stops the run (`ModelMismatchError`) |
| 4 | Probe with `maxOutputTokens` 16 | Thinking tokens used the whole budget; the response had no parts | None | Schema calls set the thinking level (`low`) and no tiny output cap |
| 5 | Quota check (my mistake) | Model probes plus a 16-request burst test (to read the per-minute limit) used about 15 of the 20 requests the free tier allows per day | Only 5 dev letters ran on day 1 | Recorded; quota limits are now known (5/min, 20/day), so no further probing is needed |
| 6 | Dev extraction (`switchback extract-letters --set dev --prompt v1`) | 429 `GenerateRequestsPerDayPerProjectPerModel-FreeTier`, value 20 | Stopped cleanly after 5 letters; progress and cache on disk | Blocked item B-1 in `docs/requests.md`; resumable command; a run queued after the 03:00 EST reset |
| 7 | Fetch of Kulldorff & Silva (2017) Table 1 for the MaxSPRT oracle test | PubMed cookie gate; the REVSTAT site redirected to a maintenance page | The published-table check of MaxSPRT critical values is pending | MaxSPRT checked by exact calculation and Monte Carlo instead; the oracle test stays listed as pending |
| 8 | MaxSPRT exact type I error, first version (`signals/maxsprt.py`) | Ignored signals where the k-th event arrives before the horizon T but the boundary a_k lies beyond T (surveillance ends at T, so the condition is N(min(a_k, T)) < k) | None: found while writing the Monte Carlo test, fixed before the code was committed (ec34c14) | The horizon is added as a final check point; Monte Carlo agrees with 0.05 at T = 2 and 10 |
| 9 | `uv run mypy switchback tests` | 9 errors in older test files outside the configured mypy scope | None: CI runs plain `uv run mypy` (configured paths), which passes | No change; noted here so the difference is visible |
