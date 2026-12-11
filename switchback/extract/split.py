"""Development / test split of the in-scope warning letters (Phase 4).

20% of letters go to the development set, where the extraction prompt may be iterated; 80% are
held out as the test set, run only with the frozen prompt. The split is stratified by issue
year and seeded: within each year, letters are sorted by URL, shuffled with
``random.Random(f"{SEED}-{year}")`` and the first ``round(DEV_FRACTION * n)`` go to dev.
The split covers every in-scope letter, including those without charge citations (they are
extracted but have no ground truth). The assignment is committed in
``results/warning_letter_split.json`` before any model is run.
"""

from __future__ import annotations

import random
from collections import defaultdict
from typing import Any

SEED = 20261211
DEV_FRACTION = 0.20


def split(letters: list[dict[str, Any]]) -> dict[str, str]:
    """Map each ``letter_url`` to ``"dev"`` or ``"test"``."""
    by_year: dict[str, list[str]] = defaultdict(list)
    for letter in letters:
        by_year[str(letter["letter_issue_date"])[:4]].append(letter["letter_url"])
    assignment: dict[str, str] = {}
    for year in sorted(by_year):
        urls = sorted(set(by_year[year]))
        random.Random(f"{SEED}-{year}").shuffle(urls)  # noqa: S311 (sampling, not security)
        n_dev = round(DEV_FRACTION * len(urls))
        for position, url in enumerate(urls):
            assignment[url] = "dev" if position < n_dev else "test"
    return assignment


def write_split() -> dict[str, Any]:
    """Compute the split from the staged letters and write the results file."""
    import pyarrow.parquet as pq

    from switchback.extract.cfr import letter_truth
    from switchback.ingest.paths import STAGED_DIR
    from switchback.provenance import REPO_ROOT, current_provenance, write_results

    letters = pq.read_table(STAGED_DIR / "fda_warning_letters" / "letter_text.parquet").to_pylist()
    assignment = split(letters)
    counts: dict[str, dict[str, int]] = defaultdict(lambda: {"dev": 0, "test": 0})
    with_truth = {"dev": 0, "test": 0}
    for letter in letters:
        part = assignment[letter["letter_url"]]
        counts[str(letter["letter_issue_date"])[:4]][part] += 1
        if letter_truth(letter["text"]).categories:
            with_truth[part] += 1
    summary = {
        "method": "switchback/extract/split.py",
        "seed": SEED,
        "dev_fraction": DEV_FRACTION,
        "letters": len(letters),
        "by_year": dict(sorted(counts.items())),
        "with_ground_truth": with_truth,
        "assignment": dict(sorted(assignment.items())),
    }
    write_results(REPO_ROOT / "results" / "warning_letter_split.json", summary,
                  current_provenance())  # fmt: skip
    return summary
