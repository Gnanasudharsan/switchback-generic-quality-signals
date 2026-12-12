# Warning-letter extraction: evaluation method (Phase 4)

How the Phase 4 extractor is scored. The rules were fixed before any test-set output was
examined: ADR 0006 (rule 5) and D-021 (evaluation plan logged at 83e1e42, before the prompt was
frozen at 6fac8c3 and before the test run started). Code: `switchback/extract/evaluate.py`,
`switchback/extract/quote_audit.py`. Command: `uv run switchback evaluate-letters --set test
--prompt v4` (or `--set dev`).

## What is scored

- **Letters.** The dev set (128 letters) and the test set (510), split before any model run
  (seed 20261211, stratified by issue year; `results/warning_letter_split.json`). One dev
  letter is excluded from dev scoring because its sentence was a worked example in prompt v3
  (`aerosol-and-liquid-packaging-inc-676746-07242024`); the test set has no exclusions.
- **Ground truth.** The 21 CFR sections a letter cites for its charges, mapped to seven
  categories by a fixed table (`docs/warning-letter-cfr-categories.md`); no model and no human
  labels. Letters without a charge citation have no ground truth and are not scored for
  categories (142 of 638 in-scope letters, 22%; a stated limitation).
- **Not scored.** Product types and severity cues (no automatic ground truth).

## Category scores

Per letter and category *c*, with truth *T* and prediction *P*:

- TP if *c* is in both; FP if only in *P*; FN if only in *T*;
- except **ambiguity disagreements**: an extra category that is the alternative of an
  ambiguous citation in the letter, or a missed category supported only by ambiguous citations.
  They are listed separately and left out of the main score.

Reported per category (precision and recall with Wilson 95% intervals) and pooled: **micro**
scores (pooled counts, Wilson intervals) and **macro** scores (unweighted mean over categories
with any truth or prediction); F1 from precision and recall.

- **Strict score**, reported next to the main score: every ambiguity disagreement counted as an
  error (an extra alternative as FP, a missed ambiguous-only category as FN).

## Two views (owner R-037)

1. **End-to-end (primary).** Every letter with ground truth; a rejected letter counts as an
   empty prediction, so all its true categories are misses. This is the extractor's real
   performance, retries and rejections included.
2. **Accepted letters only (secondary).** Only letters whose extraction was accepted. Shows how
   good accepted extractions are. Precision equals the end-to-end value (a rejected letter
   predicts nothing); recall is higher by construction and must not be read as the system's
   recall.

## Quote verification (its own result)

Every evidence quote must be found in the letter: exact match after normalization v2, ignoring
only the case of the quote's first character and one trailing `. , ; :` (matching v3). A letter
whose quotes fail after one retry, or whose output is invalid or cut off twice, is `rejected`.
Over all letters of the set (after exclusions, with or without ground truth):

- share of letters rejected for altered quotes (Wilson 95%), share rejected for any reason, and
  the count rejected for other reasons only;
- share with an altered quote on the first attempt, and how many the retry recovered;
- cut-off answers (output cap reached; R-040): attempts, letters, letters rejected after them;
- failed quotes by type, from fixed rules applied to the cached responses (never a new model
  call): hallucinated, ellipsis, space before punctuation, Unicode quotes/dashes, hyphenated
  line break, capitalization, edited ending, omitted or changed words;
- evidence verification rate: verbatim quotes over all quotes, first attempts and all attempts.

## Outputs

- Test set: `results/warning_letter_extraction_eval.json` (the Phase 4 result).
- Dev set: `results/warning_letter_dev_eval_v4.json` (same format; used to choose and freeze the
  prompt, so it is not an unbiased estimate).
- Every file carries provenance (git commit, tree state, seeds) and lists its limitations.

## How to read the numbers

The ground truth is FDA's own citations, and the model sees the letter, citations included, so a
high score partly reflects reading citations correctly. Category boundaries are judgment calls;
the strict score and the listed ambiguity disagreements show their effect. Extractions restate
what a letter says: signals for review, not evidence of a quality defect.
