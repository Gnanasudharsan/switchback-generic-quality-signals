# Numbers trace

Every number shown on the website, in the README, or in the blog post maps to a results file and the
script or query that produced it. Numbers that are not in this table must not be published.

| Number | Where shown | Results file | Produced by |
|---|---|---|---|
| Phase 4 test-set scores (end-to-end and accepted-only micro/macro, strict, per category, Wilson 95% intervals) | `docs/warning-letter-evaluation.md` (Results) | `results/warning_letter_extraction_eval.json` | `switchback evaluate-letters --set test --prompt v4` |
| Phase 4 dev-set scores, same format | `docs/warning-letter-evaluation.md` (Results) | `results/warning_letter_dev_eval_v4.json` | `switchback evaluate-letters --set dev --prompt v4` |
| Quote-verification rejection rates, failure types, cut-off counts | `docs/warning-letter-evaluation.md` (Results) | same two files, `quote_verification` | same commands (cached responses only) |
| Extraction rows loaded (dev 128, test 510; accepted/rejected) | `docs/data-catalog.md` (Phase 4) | `results/letter_extractions_build.json` | `switchback load-extractions`, then the `extract` Dataform tag |
| Model build after the load (35 tables, 84 assertions) | `docs/data-catalog.md` (Phase 4) | `results/models_build.json` | `make models` |
