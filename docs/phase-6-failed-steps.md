# Phase 6 failed steps and fixes

Every step that failed or had to be redone in Phase 6, with the fix. Deviations are in
`docs/deviations.md`.

| # | Step | What failed | Fix | Reference |
|---|---|---|---|---|
| 1 | Synthea run | Full CSV export of 10,000 people was 5.4 GB | Deleted the CSVs the simulator does not read (own, regenerable output); 199 MB kept | U-20, `sim/synthea/VERSION` |
| 2 | Molecule selection | Hypothyroidism, epilepsy and depression rows below 100 members | Rows dropped by the plan's own rule; 2 molecules, 8 cells | D-027 (1) |
| 3 | Name check | "Pellwick Pharmaceuticals" scored 90.9 against real labeler names | Replaced by "Pellwick Labs" as the plan requires | D-027 (2), `results/simulation/v1/name_check.json` |
| 4 | Table build watcher | The first wait loop used `\|` in a `pgrep` pattern and exited at once | Re-armed with an extended-regex pattern; builds finished (MaxSPRT 218 s, CUSUM 477 s) | session log |
| 5 | Lint and types | ruff (long lines, noqa) and mypy (array vs int, Any returns) errors in the new package | Fixed before the first commit | 1b75d63 |
| 6 | Empirical Bayes unit test | Point-mass prior made every cell alarm on null data (182/200) | Prior-variance floor at the pooled rate's sampling variance, before any replicate | D-027 (7) |
| 7 | `.gitignore` | `synthea/` also ignored `sim/synthea/VERSION` | Ignore `data/synthea/`, un-ignore `sim/synthea/` | 1b75d63 |
| 8 | Results steps | Each results file dirtied the tree for the next CLI step | Committed between steps | 50ba943, bec6aff |
| 9 | Evaluation provenance | `evaluation.json` recorded a dirty tree (provenance captured after the SVGs were written) | Provenance captured first; re-run identical | D-029 |
| 10 | (d), (e), composite | ~100% family-wise false alarms on no-defect replicates; switch-rate drift in the simulator | Diagnosed as a simulator cold-start bug (owner R-048.C1); fixed in plan v2 by a warm-up | D-030, D-032 |
| 11 | v2 timing step | Stockout marker −1 collided with warm-up week −1 (manufacturer −1; `bincount` error) | Marker changed to −10⁶; v1 draws verified identical; regression test | D-033, 6310531 |
| 12 | v2 code commit | `ruff format --check` piped through `tail` hid a formatting failure | Formatted and pushed before CI ran on it; checks no longer piped without `pipefail` | bd61457 |
| 13 | Site export CI | Prettier checked the generated JSON in `site/public/data` | Generated JSON added to `.prettierignore` | 76e8f73 |
