# ADR 0006: Warning-letter extraction with an LLM, evaluated against cited 21 CFR sections

- Status: accepted by the owner 2026-12-11 (R-027), with the model changed (R-028; see Amendment)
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

## Amendment (2026-12-11, owner R-027 and R-028; D-018 amendments)

- **Model:** local `qwen3:14b` served by Ollama (Q4_K_M, 9.3 GB), pinned by digest
  `bdbd181c33f2…`; model id recorded per response as `qwen3:14b@bdbd181c33f2`. The client
  (`OllamaClient`) checks the local digest before every uncached request and refuses any other.
  Temperature 0, seed 20261211, thinking off, context window 16,384 tokens, output cap 2,048; a
  cut output or a prompt that fills the window is an error, never a silent truncation.
- **Why it changed:** the Gemini free tier allows 20 requests/day (about 32 days for 638
  letters); Groq's free tier for `openai/gpt-oss-120b` allows 8,000 tokens/minute and 200K
  tokens/day (about 16 days; `results/groq_capacity.json`). The owner chose a local model.
- **Stack note:** CLAUDE.md lists Gemini behind a provider-agnostic wrapper; the wrapper stays and
  the Gemini client is kept for the exploratory comparison only.
- **Exploratory comparison:** the 22 dev letters run on `gemini-3.6-flash` live in their own
  output folder and are scored separately, labeled exploratory
  (`results/warning_letter_exploratory_gemini_dev_v1.json`); they are not in the main evaluation.
- **Scores:** a strict score (ambiguity disagreements counted as errors) is reported next to the
  main score; letters without a charge citation (142 of 638, 22%) are a stated limitation.
- **Schema:** the Gemini-style response schema is converted to standard JSON Schema for Ollama
  (`to_json_schema`; lower-case types, `additionalProperties: false`).
- **Run time (measured on one dev letter):** about 160 s with one retry on an Apple M4 with 16 GB
  memory, about 90 prompt tokens/s and 8 output tokens/s.


## Amendment 2 (2026-12-11/12, owner R-033 to R-040; D-021)

All changes below were made on the development set, or before the first test-set result was
examined, and are logged in D-021 with their commits.

- **Quote matching.** Normalization v2 (applied to quote and letter alike): Unicode NFKC, smart
  quotes and dashes to ASCII, soft hyphens removed, hyphenated line breaks rejoined, whitespace
  collapsed, no space before `, . ; : ) ]` or between `)` and `-`. Matching v3
  (`quote_in_letter`): after normalization, only the case of the quote's first character and one
  trailing `. , ; :` are ignored. Everything inside the quote must match exactly; there is no
  fuzzy matching (changed or omitted words, edited citations and ellipses fail). The version is
  recorded on every output line.
- **Prompt iteration, capped at three rounds on the first 15 dev letters (R-034).** v2 (quote
  rules) 5/15 rejected; v3 (boundary rules plus a worked example) 8/15; v4 (v2 wording plus one
  invented example, checked absent from all 638 letters) with matching v3, 2/15. v4 was chosen
  and frozen before any test letter: sha256 `032f01cb…6a61`
  (`results/warning_letter_prompt_freeze.json`). A worked example in a frozen prompt must be
  invented (R-035.3).
- **Retry note.** The retry lists every failed quote in full with how to fix it. On the dev set
  it recovered no letter: at temperature 0 the model repeats the same quote.
- **Dev-scoring exclusion.** The dev letter whose sentence was v3's worked example
  (`aerosol-and-liquid-packaging-inc-676746-07242024`) is left out of dev scoring and listed.
- **Evaluation views (R-037).** (1) End-to-end, rejected letters counted as empty predictions
  (primary); (2) accepted letters only (secondary); both with Wilson 95% intervals, main and
  strict. (3) A separate quote-verification result: the share of letters rejected because
  quotes were altered, the share with an altered quote on the first attempt, other rejection
  reasons, cut-off answers, and failed quotes by type (`switchback/extract/quote_audit.py`, fixed
  rules, cached responses only). Denominator: all letters of the set after exclusions.
- **Cut-off answers (R-040).** An answer that reaches the 2,048-token output cap is invalid
  output under rule 3 above: one retry with a note asking for a briefer answer, then `rejected`.
  Every other model error stops the run. Model settings unchanged.
- **Operations.** Runs are detached from the session; a disk guard pauses the run when free
  space falls below 20 GB (macOS swap grows while the ~11 GB model is loaded), unloads the model,
  and resumes once 25 GB are free (`infra/scripts/extract_guarded.sh`).
- **Outcome (2026-12-12).** Test run on frozen v4 finished: 510 letters, 395 accepted, 115
  rejected (113 for altered quotes, 2 for evidence under an unlisted category); two cut-off
  answers, neither letter rejected because of the cut. Scores and intervals are in
  `results/warning_letter_extraction_eval.json`, summarized in `docs/warning-letter-evaluation.md`.
  The quote audit had to skip cut-off attempts (D-022).
