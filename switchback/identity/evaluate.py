"""Held-out evaluation of the name rules against exact-identifier truth.

Units
    A unit is a distinct raw firm name that carries an identifier (labeler code, FEI or DUNS)
    and is not a junk name.

Truth (two versions)
    *strict*: names are one true firm if they share an identifier (after the same consistency
    filter resolution uses, ``resolve.consistent_names``); identical raw names are joined.
    *same-characters*: strict, plus names that are identical once case, punctuation and
    ``&``/``AND`` are ignored (legal forms are kept, so ``Inc`` vs ``LLC`` still differ).
    An FEI identifies a site and a labeler code one of possibly several codes of a company, so
    strict truth splits one company into several "firms" whenever its sites or codes differ;
    such pairs show up as false positives. Same-characters truth removes the most obvious of
    these. Both are reported; precision against either is a lower bound.

Prediction
    The name rules alone (identifiers hidden): ``exact`` (same name key), ``exact+compact``,
    and ``all`` (plus the fuzzy rule at the chosen threshold).

Metrics
    Pairwise precision/recall over pairs of units, and B-cubed (per-unit) precision/recall,
    which large firms dominate less. 95% CIs: bootstrap over true firms (200 replicates, seed
    20261208), using each true firm's additive share of TP, true pairs and predicted pairs.

Held-out split
    Strict true firms are split by a hash of their smallest identifier into *dev* (used only to
    choose the fuzzy threshold, by best pairwise F0.5 against same-characters truth) and *test*
    (reported). Name rules run separately on each half.
"""

from __future__ import annotations

import hashlib
import random
import re
from collections import Counter, defaultdict
from collections.abc import Sequence
from typing import Any

from switchback.identity.mentions import Mention
from switchback.identity.resolve import UnionFind, _modal_key, consistent_names, is_junk, resolve

THRESHOLDS = tuple(round(0.84 + 0.01 * i, 2) for i in range(14))  # 0.84 .. 0.97
BOOTSTRAP_REPLICATES = 200
SEED = 20261208
_NON_ALNUM = re.compile(r"[^A-Z0-9]")


def same_characters(raw: str) -> str:
    """Raw name with case, punctuation, spaces and ``&``/``AND`` ignored (legal forms kept)."""
    return _NON_ALNUM.sub("", raw.upper().replace("&", "AND"))


def strict_truth(
    mentions: Sequence[Mention], junk_keys: frozenset[str]
) -> tuple[list[str], list[int], list[str]]:
    """Units (distinct raw names), strict true-firm index per unit, and dev/test split."""
    with_id = [
        m for m in mentions if m.id_type and m.id_value and not is_junk(m.name_key, junk_keys)
    ]
    names = sorted({m.raw_name for m in with_id})
    index = {name: i for i, name in enumerate(names)}
    uf = UnionFind(len(names))
    smallest_id = dict.fromkeys(names, "~")  # "~" sorts after every identifier
    by_id: dict[str, list[Mention]] = defaultdict(list)
    for m in with_id:
        by_id[f"{m.id_type}:{m.id_value}"].append(m)
    for ident, group in sorted(by_id.items()):
        keys = [m.name_key for m in group]
        weights = [m.n_records for m in group]
        modal = _modal_key(list(range(len(group))), keys, [False] * len(group), weights)
        linked = [m for m in group if consistent_names(m.name_key, modal)]
        for m in linked:
            smallest_id[m.raw_name] = min(smallest_id[m.raw_name], ident)
        for m in linked[1:]:
            uf.union(index[linked[0].raw_name], index[m.raw_name])
    roots = [uf.find(i) for i in range(len(names))]
    cluster_label: dict[int, str] = {}
    for i, root in enumerate(roots):
        label = smallest_id[names[i]] if smallest_id[names[i]] != "~" else names[i]
        cluster_label[root] = min(cluster_label.get(root, label), label)
    split = [
        "dev" if int(hashlib.sha256(cluster_label[r].encode()).hexdigest(), 16) % 2 == 0 else "test"
        for r in roots
    ]
    return names, roots, split


def join_same_characters(names: list[str], truth: list[int]) -> list[int]:
    """Strict truth plus links between names with the same characters."""
    uf = UnionFind(len(names))
    first_of_truth: dict[int, int] = {}
    first_of_chars: dict[str, int] = {}
    for i, name in enumerate(names):
        uf.union(i, first_of_truth.setdefault(truth[i], i))
        uf.union(i, first_of_chars.setdefault(same_characters(name), i))
    return [uf.find(i) for i in range(len(names))]


def _c2(k: float) -> float:
    return k * (k - 1) / 2


def per_firm_terms(truth: list[int], pred: list[str]) -> dict[int, dict[str, float]]:
    """Additive terms per true firm: pairwise TP/true/predicted pairs and B-cubed sums."""
    size_pred = Counter(pred)
    size_true = Counter(truth)
    cell = Counter(zip(truth, pred, strict=True))
    terms: dict[int, dict[str, float]] = defaultdict(
        lambda: {"tp": 0.0, "true": 0.0, "pred": 0.0, "units": 0.0, "b3p": 0.0, "b3r": 0.0}
    )
    for (t, p), k in cell.items():
        row = terms[t]
        row["tp"] += _c2(k)
        row["pred"] += k * (size_pred[p] - 1) / 2  # this firm's share of predicted pairs
        row["units"] += k
        row["b3p"] += k * k / size_pred[p]
        row["b3r"] += k * k / size_true[t]
    for t, n in size_true.items():
        terms[t]["true"] = _c2(n)
    return terms


def metrics(
    terms: dict[int, dict[str, float]], weights: Counter[int] | None = None
) -> dict[str, float]:
    total: dict[str, float] = defaultdict(float)
    for t, row in terms.items():
        w = 1 if weights is None else weights.get(t, 0)
        for key, value in row.items():
            total[key] += w * value
    units = total["units"] or 1.0
    return {
        "pairwise_precision": total["tp"] / total["pred"] if total["pred"] else 1.0,
        "pairwise_recall": total["tp"] / total["true"] if total["true"] else 1.0,
        "bcubed_precision": total["b3p"] / units,
        "bcubed_recall": total["b3r"] / units,
        "true_pairs": total["true"],
        "predicted_pairs": total["pred"],
    }


def bootstrap_ci(terms: dict[int, dict[str, float]], rng: random.Random) -> dict[str, list[float]]:
    firms = sorted(terms)
    draws = [
        metrics(terms, Counter(rng.choice(firms) for _ in firms))
        for _ in range(BOOTSTRAP_REPLICATES)
    ]
    out: dict[str, list[float]] = {}
    for key in ("pairwise_precision", "pairwise_recall", "bcubed_precision", "bcubed_recall"):
        values = sorted(d[key] for d in draws)
        out[key] = [values[int(0.025 * len(values))], values[int(0.975 * len(values)) - 1]]
    return out


def predict(names: list[str], rules: str, threshold: float, junk_keys: frozenset[str]) -> list[str]:
    """Predicted firm per unit from the name rules only."""
    units = [Mention("eval", name) for name in names]
    if rules == "exact":
        return [u.name_key for u in units]
    if rules == "exact+compact":
        return [u.compact_key for u in units]
    res = resolve(units, use_identifiers=False, threshold=threshold, junk_keys=junk_keys)
    return list(res.firm_of)


def f_beta(precision: float, recall: float, beta: float = 0.5) -> float:
    if precision + recall == 0:
        return 0.0
    b2 = beta * beta
    return (1 + b2) * precision * recall / (b2 * precision + recall)


def examples(
    names: list[str], truth: list[int], pred: list[str], kind: str, limit: int = 20
) -> list[list[str]]:
    """Name pairs that are false positives (``fp``) or false negatives (``fn``)."""
    group_by = pred if kind == "fp" else truth
    groups: dict[Any, list[int]] = defaultdict(list)
    for i, g in enumerate(group_by):
        groups[g].append(i)
    out: list[list[str]] = []
    for members in sorted(groups.values(), key=lambda ms: names[ms[0]]):
        for pos, a in enumerate(members):
            for b in members[pos + 1 :]:
                wrong = truth[a] != truth[b] if kind == "fp" else pred[a] != pred[b]
                if wrong:
                    out.append([names[a], names[b]])
                    break
            if len(out) >= limit:
                return out
    return out


def evaluate(mentions: Sequence[Mention], junk_keys: frozenset[str]) -> dict[str, Any]:
    """Choose the fuzzy threshold on dev; report test metrics with 95% CIs."""
    names, strict, split = strict_truth(mentions, junk_keys)
    half: dict[str, dict[str, Any]] = {}
    for part in ("dev", "test"):
        idx = [i for i, s in enumerate(split) if s == part]
        part_names = [names[i] for i in idx]
        part_strict = [strict[i] for i in idx]
        half[part] = {
            "names": part_names,
            "strict": part_strict,
            "same_characters": join_same_characters(part_names, part_strict),
        }

    dev = half["dev"]
    grid = []
    for threshold in THRESHOLDS:
        pred = predict(dev["names"], "all", threshold, junk_keys)
        m = metrics(per_firm_terms(dev["same_characters"], pred))
        grid.append({"threshold": threshold, "pairwise_precision": m["pairwise_precision"],
                     "pairwise_recall": m["pairwise_recall"],
                     "f05": f_beta(m["pairwise_precision"], m["pairwise_recall"])})  # fmt: skip
    chosen = max(grid, key=lambda g: (g["f05"], g["threshold"]))["threshold"]

    test = half["test"]
    rng = random.Random(SEED)  # noqa: S311 - reproducible resampling, not security
    report: dict[str, Any] = {}
    for rules in ("exact", "exact+compact", "all"):
        pred = predict(test["names"], rules, chosen, junk_keys)
        report[rules] = {}
        for truth_name in ("strict", "same_characters"):
            terms = per_firm_terms(test[truth_name], pred)
            report[rules][truth_name] = {**metrics(terms), "ci95": bootstrap_ci(terms, rng)}
        if rules == "all":
            report["examples_false_positive"] = examples(
                test["names"], test["same_characters"], pred, "fp"
            )
            report["examples_false_negative"] = examples(
                test["names"], test["same_characters"], pred, "fn"
            )
    return {
        "units": len(names),
        "strict_true_firms": len(set(strict)),
        "dev_units": len(dev["names"]),
        "test_units": len(test["names"]),
        "threshold_grid_dev": grid,
        "chosen_threshold": chosen,
        "test": report,
    }
