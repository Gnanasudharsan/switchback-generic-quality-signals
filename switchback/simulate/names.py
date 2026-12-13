"""Check that the fictional manufacturer names do not match any real firm name (plan 3).

Every firm name in the project's identity tables (resolved firm names and every raw name mention
from recalls, warning letters, import alerts, inspections, NDC labelers and FAERS) is compared with
each fictional name. A name fails on an exact match of the normalised name or a fuzzy match with a
token-set ratio of 90 or more.

The token-set ratio follows the usual definition (as in the fuzzywuzzy/rapidfuzz libraries): split
both names into word sets, then take the best of three similarity ratios between the sorted
shared words and the shared words plus each side's remaining words. The similarity ratio is
``difflib.SequenceMatcher.ratio()`` scaled to 0-100, so no new dependency is needed.
"""

from __future__ import annotations

import difflib
import re
from pathlib import Path
from typing import Any

import pandas as pd

from switchback.provenance import REPO_ROOT
from switchback.simulate import config as c

IDENTITY_DIR = REPO_ROOT / "data" / "staged" / "identity"
FUZZY_THRESHOLD = 90.0


def normalise(name: str) -> str:
    """Lower case, punctuation to spaces, single spaces."""
    return " ".join(re.sub(r"[^a-z0-9]+", " ", name.lower()).split())


def _ratio(a: str, b: str) -> float:
    if not a and not b:
        return 100.0
    return 100.0 * difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def token_set_ratio(a: str, b: str) -> float:
    """Token-set similarity (0-100) of two names after normalisation."""
    tokens_a = set(normalise(a).split())
    tokens_b = set(normalise(b).split())
    shared = " ".join(sorted(tokens_a & tokens_b))
    only_a = " ".join(sorted(tokens_a - tokens_b))
    only_b = " ".join(sorted(tokens_b - tokens_a))
    combined_a = f"{shared} {only_a}".strip()
    combined_b = f"{shared} {only_b}".strip()
    scores = [_ratio(combined_a, combined_b)]
    if shared:
        scores += [_ratio(shared, combined_a), _ratio(shared, combined_b)]
    return max(scores)


def real_firm_names(identity_dir: Path = IDENTITY_DIR) -> list[str]:
    """Distinct real firm names: resolved names and every raw mention."""
    firms = pd.read_parquet(identity_dir / "firms.parquet", columns=["firm_name"])
    mentions = pd.read_parquet(identity_dir / "firm_mentions.parquet", columns=["raw_name"])
    names = set(firms["firm_name"].dropna().astype(str))
    names |= set(mentions["raw_name"].dropna().astype(str))
    return sorted(n for n in names if n.strip())


def check_names(
    fictional: tuple[str, ...] = c.MANUFACTURERS, real: list[str] | None = None
) -> dict[str, Any]:
    """For each fictional name: exact matches, matches at or above the threshold, closest names."""
    real_names = real_firm_names() if real is None else real
    out: dict[str, Any] = {"threshold": FUZZY_THRESHOLD, "n_real_names": len(real_names)}
    results = []
    for name in fictional:
        key = normalise(name)
        scored = sorted(
            ((token_set_ratio(name, other), other) for other in real_names), reverse=True
        )
        exact = [other for other in real_names if normalise(other) == key]
        fuzzy = [{"name": o, "score": round(s, 1)} for s, o in scored if s >= FUZZY_THRESHOLD]
        results.append(
            {
                "fictional": name,
                "exact_matches": exact,
                "fuzzy_matches": fuzzy,
                "closest": [{"name": o, "score": round(s, 1)} for s, o in scored[:5]],
                "passes": not exact and not fuzzy,
            }
        )
    out["names"] = results
    out["all_pass"] = all(r["passes"] for r in results)
    return out
