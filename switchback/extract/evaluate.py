"""Evaluate warning-letter extractions against the 21 CFR ground truth (Phase 4).

Rules fixed before any test-set output exists (``docs/adr/0006-warning-letter-extraction.md``):

* **Letters evaluated:** letters of the set with at least one charge citation. Letters without
  one have no ground truth; they are counted and left out.
* **Rejected extractions** (quotes not verbatim after one retry, or invalid output) count as
  an empty prediction (every true category missed). Their number is reported.
* **Per letter and category** *c*, with truth *T* (``cfr.letter_truth``) and prediction *P*:
  TP if *c* is in both; FP if only in *P*, unless *c* is an alternative of an ambiguous charge
  citation in the letter (then an **ambiguity disagreement**); FN if only in *T*, unless every
  citation supporting *c* is ambiguous (then an ambiguity disagreement). Ambiguity
  disagreements are listed and not counted in precision or recall.
* **Strict score** (owner addition, R-027.2): the same counts with every ambiguity
  disagreement counted as an error (an extra alternative as FP, a missed ambiguous-only
  category as FN). Reported next to the main score.
* **Limitation:** letters without a charge citation are not evaluated (142 of 638, 22%, over
  both sets; ``results/warning_letter_split.json``).
* **Scores:** precision and recall per category with Wilson 95% intervals; micro scores (pooled
  counts, with Wilson intervals) and macro scores (unweighted mean over categories with any
  truth or prediction); F1 from precision and recall.
* **Dev-scoring exclusions** (owner R-035): a dev letter whose text was used inside a prompt
  (prompt v3's worked example) is left out of dev scoring and listed. The test set has none.
* **Two views** (owner R-037): (1) **end-to-end**, rejected letters counted as empty predictions
  (primary; the top-level scores), and (2) **accepted letters only** (secondary,
  ``accepted_only``), each with Wilson 95% intervals, main and strict.
* **Quote-verification result** (owner R-037, ``quote_verification``): over all letters of the
  set (after exclusions, with or without ground truth), the share rejected because evidence
  quotes were altered, the share with an altered quote on the first attempt, rejections for
  other reasons, cut-off answers (R-040), and the failed quotes by type
  (``switchback.extract.quote_audit``).
* **Evidence verification rate:** quotes found verbatim in the letter (whitespace-normalized)
  over all quotes returned, on first attempts and on all attempts.
"""

from __future__ import annotations

import json
from collections import defaultdict
from typing import Any

from switchback.extract.cfr import CATEGORIES, letter_truth
from switchback.models import wilson

DEV_SCORING_EXCLUSIONS: dict[str, str] = {
    "https://www.fda.gov/inspections-compliance-enforcement-and-criminal-investigations/"
    "warning-letters/aerosol-and-liquid-packaging-inc-676746-07242024": (
        "its 21 CFR 211.100(a) charge sentence is the worked example in prompt v3 (D-021, R-035)"
    ),
}


def apply_exclusions(
    lines: list[dict[str, Any]], set_name: str
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """(lines kept for scoring, excluded letters with reasons); only the dev set has exclusions."""
    if set_name != "dev":
        return lines, []
    kept = [x for x in lines if x["letter_url"] not in DEV_SCORING_EXCLUSIONS]
    excluded = [
        {"letter_url": x["letter_url"], "reason": DEV_SCORING_EXCLUSIONS[x["letter_url"]]}
        for x in lines
        if x["letter_url"] in DEV_SCORING_EXCLUSIONS
    ]
    return kept, excluded


def f1(precision: float | None, recall: float | None) -> float | None:
    """Harmonic mean, or None when either is undefined or both are zero."""
    if precision is None or recall is None or precision + recall == 0:
        return None
    return 2 * precision * recall / (precision + recall)


def rate(successes: int, n: int) -> dict[str, Any]:
    """Proportion with its Wilson 95% interval."""
    return {"value": successes / n if n else None, "n": n, "ci95": wilson(successes, n)}


def scores(counts: dict[str, dict[str, int]]) -> dict[str, Any]:
    """Per-category, micro and macro precision, recall and F1 from TP/FP/FN counts."""
    per_category: dict[str, Any] = {}
    macro_p: list[float] = []
    macro_r: list[float] = []
    for category, c in counts.items():
        precision = rate(c["tp"], c["tp"] + c["fp"])
        recall = rate(c["tp"], c["tp"] + c["fn"])
        per_category[category] = {
            **c,
            "precision": precision,
            "recall": recall,
            "f1": f1(precision["value"], recall["value"]),
        }
        if precision["value"] is not None:
            macro_p.append(precision["value"])
        if recall["value"] is not None:
            macro_r.append(recall["value"])
    tp = sum(c["tp"] for c in counts.values())
    fp = sum(c["fp"] for c in counts.values())
    fn = sum(c["fn"] for c in counts.values())
    micro_p, micro_r = rate(tp, tp + fp), rate(tp, tp + fn)
    mp = sum(macro_p) / len(macro_p) if macro_p else None
    mr = sum(macro_r) / len(macro_r) if macro_r else None
    return {
        "per_category": per_category,
        "micro": {
            "precision": micro_p,
            "recall": micro_r,
            "f1": f1(micro_p["value"], micro_r["value"]),
            "tp": tp,
            "fp": fp,
            "fn": fn,
        },
        "macro": {"precision": mp, "recall": mr, "f1": f1(mp, mr)},
    }


def score_letter(
    truth_text: str, predicted: set[str]
) -> tuple[dict[str, str], list[dict[str, Any]]]:
    """Outcome per category for one letter, and its ambiguity disagreements."""
    truth = letter_truth(truth_text)
    outcome: dict[str, str] = {}
    ambiguous: list[dict[str, Any]] = []
    for category in CATEGORIES:
        in_truth, in_pred = category in truth.categories, category in predicted
        if in_truth and in_pred:
            outcome[category] = "tp"
        elif in_pred and category in truth.alternatives:
            ambiguous.append({"category": category, "kind": "extra_alternative"})
        elif in_pred:
            outcome[category] = "fp"
        elif in_truth and category in truth.ambiguous_only:
            ambiguous.append({"category": category, "kind": "missed_ambiguous_only"})
        elif in_truth:
            outcome[category] = "fn"
    return outcome, ambiguous


def evaluate(lines: list[dict[str, Any]], texts: dict[str, str]) -> dict[str, Any]:
    """Scores for a set of extraction records (one per letter)."""
    counts: dict[str, dict[str, int]] = {c: {"tp": 0, "fp": 0, "fn": 0} for c in CATEGORIES}
    disagreements: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    no_truth = rejected = 0
    quotes = {"first_total": 0, "first_verbatim": 0, "all_total": 0, "all_verbatim": 0}
    for line in lines:
        text = texts[line["letter_url"]]
        for index, attempt in enumerate(line["attempts"]):
            quotes["all_total"] += attempt.get("quotes_total", 0)
            quotes["all_verbatim"] += attempt.get("quotes_verbatim", 0)
            if index == 0:
                quotes["first_total"] += attempt.get("quotes_total", 0)
                quotes["first_verbatim"] += attempt.get("quotes_verbatim", 0)
        truth = letter_truth(text)
        if not truth.categories:
            no_truth += 1
            continue
        if line["status"] != "ok":
            rejected += 1
            predicted: set[str] = set()
        else:
            predicted = set(line["extraction"]["categories"])
        outcome, ambiguous = score_letter(text, predicted)
        for category, kind in outcome.items():
            counts[category][kind] += 1
            if kind != "tp":
                errors.append(
                    {
                        "letter_url": line["letter_url"],
                        "category": category,
                        "kind": kind,
                        "charge_sections": list(truth.charge_sections),
                    }
                )
        for item in ambiguous:
            disagreements.append(
                {
                    "letter_url": line["letter_url"],
                    **item,
                    "charge_sections": list(truth.charge_sections),
                }
            )
    strict = {c: dict(v) for c, v in counts.items()}
    for item in disagreements:
        kind = "fp" if item["kind"] == "extra_alternative" else "fn"
        strict[item["category"]][kind] += 1
    main_scores = scores(counts)
    by_kind: dict[str, int] = defaultdict(int)
    for item in disagreements:
        by_kind[f"{item['category']}:{item['kind']}"] += 1
    return {
        "letters": len(lines),
        "letters_without_ground_truth": no_truth,
        "letters_evaluated": len(lines) - no_truth,
        "letters_rejected_counted_as_empty": rejected,
        **main_scores,
        "strict": scores(strict),
        "evidence_verification": {
            "first_attempt": rate(quotes["first_verbatim"], quotes["first_total"]),
            "all_attempts": rate(quotes["all_verbatim"], quotes["all_total"]),
        },
        "ambiguity_disagreements": {"count": len(disagreements), "by_category_and_kind":
                                    dict(sorted(by_kind.items())), "items": disagreements},
        "errors": errors,
    }  # fmt: skip


def quote_verification(lines: list[dict[str, Any]]) -> dict[str, Any]:
    """Letter-level quote-verification rates (Wilson 95%) from the extraction records."""

    def altered(attempt: dict[str, Any]) -> bool:
        return any("is not verbatim" in p for p in attempt["problems"])

    n = len(lines)
    rejected = [x for x in lines if x["status"] != "ok"]
    rejected_altered = [x for x in rejected if altered(x["attempts"][-1])]
    first_altered = [x for x in lines if altered(x["attempts"][0])]

    def cut(attempt: dict[str, Any]) -> bool:
        return any(p.startswith("output cut") for p in attempt["problems"])

    letters_cut = [x for x in lines if any(cut(a) for a in x["attempts"])]
    return {
        "letters": n,
        "cut_off_answers": {
            "attempts": sum(cut(a) for x in lines for a in x["attempts"]),
            "letters_with_a_cut_answer": len(letters_cut),
            "letters_rejected_after_cut_answers": len(
                [x for x in letters_cut if x["status"] != "ok" and cut(x["attempts"][-1])]
            ),
        },
        "rejected_any_reason": rate(len(rejected), n),
        "rejected_for_altered_quotes": rate(len(rejected_altered), n),
        "rejected_for_other_reasons_only": len(rejected) - len(rejected_altered),
        "altered_quote_on_first_attempt": rate(len(first_altered), n),
        "recovered_by_retry": len([x for x in first_altered if x["status"] == "ok"]),
    }


def evaluate_set(
    set_name: str, version: str, model: str | None = None, audit: bool = True
) -> dict[str, Any]:
    """Evaluate the stored extractions of one set and prompt version (default: pinned model).

    ``audit`` classifies the failed quotes from cached responses (pinned local model only).
    """
    import pyarrow.parquet as pq

    from switchback.extract.run import MODEL, output_paths
    from switchback.ingest.paths import STAGED_DIR

    jsonl, progress_path, marker = output_paths(version, set_name, model or MODEL)
    lines = [json.loads(x) for x in jsonl.read_text().splitlines() if x]
    letters = pq.read_table(
        STAGED_DIR / "fda_warning_letters" / "letter_text.parquet", columns=["letter_url", "text"]
    ).to_pylist()
    texts = {x["letter_url"]: x["text"] for x in letters}
    progress = json.loads(progress_path.read_text())
    lines, excluded = apply_exclusions(lines, set_name)
    result = evaluate(lines, texts)
    accepted = evaluate([x for x in lines if x["status"] == "ok"], texts)
    verification = quote_verification(lines)
    if audit:
        from switchback.extract.quote_audit import find_failures, summarize_failures
        from switchback.extract.run import ollama_client

        failures = find_failures(lines, version, texts, ollama_client(lambda _: None))
        verification["failure_types"] = summarize_failures(failures)
        verification["failures"] = failures
    return {
        "set": set_name,
        "prompt_version": version,
        "prompt_sha256": progress["prompt_sha256"],
        "model": progress["model"],
        "model_versions": sorted({a["model_version"] for x in lines for a in x["attempts"]}),
        "complete": marker.exists(),
        "letters_in_set": progress["letters_in_set"],
        "excluded_from_scoring": excluded,
        "views": {
            "primary": "end-to-end: rejected letters counted as empty predictions (top level)",
            "secondary": "accepted letters only (accepted_only)",
        },
        "limitations": [
            "Letters without a 21 CFR charge citation have no ground truth and are not "
            "evaluated: 142 of 638 in-scope letters (22%) across both sets.",
            "Ambiguity disagreements are excluded from the main score; the strict score counts "
            "them as errors.",
        ],
        **result,
        "accepted_only": {
            key: accepted[key]
            for key in ("letters", "letters_evaluated", "per_category", "micro", "macro", "strict")
        },
        "quote_verification": verification,
    }
