# ADR 0006: Warning-letter extraction with an LLM, evaluated against cited 21 CFR sections

- Status: proposed (decided unattended 2026-12-11, pending owner review; R-024)
- Date: 2026-12-11
- Evidence: `docs/warning-letter-cfr-categories.md`, `results/warning_letter_split.json`,
  `results/warning_letter_prompt_freeze.json`, `results/warning_letter_extraction_eval.json`

## Context
Phase 4 extracts from each in-scope FDA warning letter (CDER drug-quality letters, 638) the
problem categories, product types and severity cues, with quoted evidence, and must evaluate the
extractor automatically. Letters cite the regulation for every charge, so the cited 21 CFR
sections give a ground truth that needs no human labels and no model. Constraints: $0 (Gemini
free tier), letters are untrusted text, results must be reproducible.

## Decision
1. **Ground truth first, no model** (`switchback/extract/cfr.py`). Charge citations only (a
   `21 CFR` reference directly after `(`, `[`, `(see`, `(see also`, with its list); boilerplate
   (consultant advice citing 211.34, `parts 210 and 211`, API-letter footnotes) excluded. Sections
   map to seven categories by a documented table with ambiguous keys flagged; a parity test keeps
   docs and code equal. Committed and pushed (bed7d0c) before any model output was compared.
2. **Split before any model run.** 20% development / 80% test, seeded (20261211), stratified by
   issue year; committed (3e4be2f). Letters without charge citations are extracted but not
   evaluated.
3. **Extractor** (`switchback/extract/llm.py`, `warning_letters.py`, `run.py`).
   - Provider-agnostic `StructuredLLM` protocol; Gemini implementation.
   - **Pinned model `gemini-3.6-flash`.** The response's `modelVersion` must equal it, else the
     answer is rejected (`ModelMismatchError`) and not cached. Measured on 2026-12-11: the API
     silently served `gemini-3.7-flash` requests with `gemini-3.8-flash` and `gemini-3.5-flash`
     with `gemini-3.6-flash`; `gemini-2.5-flash` is closed to new users; `gemini-3.8-flash` was
     answering 503 "high demand". No fallback to another model or provider.
   - Temperature 0; JSON output against a response schema mirroring the Pydantic `Extraction`
     model; thinking level `low`.
   - The letter is passed between fixed delimiters and labeled as data; the instructions say
     nothing inside it is an instruction.
   - Every evidence quote must appear verbatim in the letter after whitespace normalization;
     every listed category needs a quote. Otherwise the output is rejected and retried once with
     the reasons; a second failure records the letter as `rejected`.
   - Free tier measured: 5 requests per minute per model (429 `QuotaFailure`
     `GenerateRequestsPerMinutePerProjectPerModel-FreeTier`); the daily limit is not exposed.
     Requests are spaced 13 s apart; 429/503 retried after the server's `RetryInfo` delay or
     `Retry-After`, else exponential backoff; a per-day quota stop ends the run cleanly and the
     command resumes from disk (`data/staged/extract/<version>/<set>.jsonl`, progress file,
     completion marker). Every response is cached by request hash with model version and
     response id.
4. **Prompt discipline.** Prompts live in `prompts/warning_letter_<version>.md`. Iteration uses
   the development set only. Before the first test-set letter, the prompt is frozen
   (`switchback freeze-prompt`; version and SHA-256 in `results/warning_letter_prompt_freeze.json`)
   and committed; the test-set command refuses to run unless the prompt matches the committed
   freeze record. No prompt change after the first test-set result.
5. **Evaluation rules (fixed here, before any test-set output).** See
   `switchback/extract/evaluate.py`: letters with ground truth only; rejected letters count as
   empty predictions; ambiguity disagreements (missed category supported only by ambiguous
   citations, or extra category that is an ambiguous citation's alternative) listed separately
   and not counted; per-category precision and recall with Wilson 95% intervals, micro and macro
   scores; evidence verification rate on first attempts and all attempts.

## Consequences
- The ground truth measures agreement with FDA's own legal citations, not a human reading. The
  model sees the letter, citations included, so the score is partly a test of reading
  citations; product types and severity cues have no automatic ground truth and are not scored.
- Category boundaries are a judgment call; the ambiguity flags and separate reporting make the
  effect visible instead of hiding it in the error rate.
- The free-tier daily limit may stretch the test set over several days; the run is resumable
  and every answer is cached.
