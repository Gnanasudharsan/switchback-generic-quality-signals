"""Firm entity resolution: transparent rules applied in a fixed order.

Rules (each link records the rule that made it):

0. **Junk names** (name key shorter than 3 characters, or exactly a drug name, such as a
   labeler entered as ``C`` or ``TIZANIDINE HYDROCHLORIDE``) take part in no name rule.
1. ``identifier``: mentions with the same labeler code, FEI or DUNS are one firm, but only if
   the name is consistent with the identifier's most common name (``consistent_names``): same
   compact key, one name's words contained in the other's, or similarity >= 0.80. This keeps a
   mistyped DUNS or a junk name from merging different companies; the cost is that a firm
   renamed after an acquisition is not merged through its old identifier.
2. ``name_exact``: mentions with the same ``name_key`` are one firm.
3. ``name_compact``: mentions with the same ``compact_key`` (spaces ignored) are one firm.
4. ``fuzzy``: a firm whose mentions carry **no identifier** (recalls, import alerts, letters
   without a single FEI, Orange Book applicants) is attached to another firm when one of its
   names is similar (``difflib`` ratio >= ``threshold``) to a name of exactly one other firm in
   the same block (first word), with a margin of at least ``margin`` over any other firm, and
   no differing number in the two names. Otherwise it stays unlinked and is marked
   ``ambiguous`` if two or more firms were similar.

Fuzzy matching never merges two firms that both carry identifiers, so a parent and its
subsidiary with different labeler codes are not merged on name similarity alone.
"""

from __future__ import annotations

import difflib
import hashlib
import re
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

from switchback.identity.mentions import Mention
from switchback.identity.names import block_key

DEFAULT_THRESHOLD = 0.92  # replaced by the dev-set choice (see evaluate.choose_threshold)
DEFAULT_MARGIN = 0.03
ID_CONSISTENCY = 0.80
_NUMBER = re.compile(r"\d+")


class UnionFind:
    """Disjoint sets over 0..n-1 with path halving."""

    def __init__(self, n: int) -> None:
        self.parent = list(range(n))

    def find(self, i: int) -> int:
        while self.parent[i] != i:
            self.parent[i] = self.parent[self.parent[i]]
            i = self.parent[i]
        return i

    def union(self, a: int, b: int) -> bool:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        if rb < ra:
            ra, rb = rb, ra
        self.parent[rb] = ra
        return True


@dataclass
class Resolution:
    """Firm id and the rule that linked each mention (``none`` if it stayed on its own)."""

    firm_of: list[str]
    rule_of: list[str]
    root_of: list[int]


def similar(a: str, b: str) -> float:
    """Similarity of two name keys in [0, 1]; 0 if they contain different numbers."""
    if _NUMBER.findall(a) != _NUMBER.findall(b):
        return 0.0
    matcher = difflib.SequenceMatcher(None, a, b, autojunk=False)
    if matcher.real_quick_ratio() < 0.8 or matcher.quick_ratio() < 0.8:
        return 0.0
    return matcher.ratio()


def is_junk(key: str, junk_keys: frozenset[str]) -> bool:
    """True for a name key that cannot identify a firm (too short, or a drug name)."""
    return len(key) < 3 or key in junk_keys


def consistent_names(a: str, b: str) -> bool:
    """Whether two name keys plausibly name the same entity (used inside one identifier)."""
    if a.replace(" ", "") == b.replace(" ", ""):
        return True
    words_a, words_b = set(a.split()), set(b.split())
    smaller = words_a if len(words_a) <= len(words_b) else words_b
    if len("".join(smaller)) >= 4 and (words_a <= words_b or words_b <= words_a):
        return True
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() >= ID_CONSISTENCY


def _modal_key(members: list[int], keys: list[str], junk: list[bool], weight: list[int]) -> str:
    """Most common non-junk name key in a group (by mentions, then records, then text)."""
    tally: dict[str, tuple[int, int]] = {}
    for i in members:
        if junk[i]:
            continue
        count, records = tally.get(keys[i], (0, 0))
        tally[keys[i]] = (count + 1, records + weight[i])
    if not tally:
        return ""
    return min(tally, key=lambda k: (-tally[k][0], -tally[k][1], k))


def _union_by(uf: UnionFind, rule: list[str], groups: dict[str, list[int]], name: str) -> None:
    for members in groups.values():
        first = members[0]
        for other in members[1:]:
            if uf.union(first, other):
                for i in (first, other):
                    if rule[i] == "none":
                        rule[i] = name


def resolve(
    mentions: Sequence[Mention],
    *,
    use_identifiers: bool = True,
    threshold: float = DEFAULT_THRESHOLD,
    margin: float = DEFAULT_MARGIN,
    junk_keys: frozenset[str] = frozenset(),
) -> Resolution:
    """Cluster mentions into firms. ``use_identifiers=False`` is the name-only evaluation mode."""
    n = len(mentions)
    uf = UnionFind(n)
    rule = ["none"] * n
    keys = [m.name_key for m in mentions]
    junk = [is_junk(k, junk_keys) for k in keys]
    weight = [m.n_records for m in mentions]

    if use_identifiers:
        by_id: dict[str, list[int]] = defaultdict(list)
        for i, m in enumerate(mentions):
            if m.id_type and m.id_value:
                by_id[f"{m.id_type}:{m.id_value}"].append(i)
        consistent: dict[str, list[int]] = {}
        for ident, members in by_id.items():
            modal = _modal_key(members, keys, junk, weight)
            consistent[ident] = [
                i for i in members if junk[i] or not modal or consistent_names(keys[i], modal)
            ]
        _union_by(uf, rule, consistent, "identifier")

    by_key: dict[str, list[int]] = defaultdict(list)
    by_compact: dict[str, list[int]] = defaultdict(list)
    for i, m in enumerate(mentions):
        if keys[i] and not junk[i]:
            by_key[keys[i]].append(i)
            by_compact[m.compact_key].append(i)
    _union_by(uf, rule, by_key, "name_exact")
    _union_by(uf, rule, by_compact, "name_compact")

    # Fuzzy step: compare distinct name keys within a block, at firm level.
    has_id = defaultdict(bool)
    if use_identifiers:
        for i, m in enumerate(mentions):
            if m.id_type and m.id_value:
                has_id[uf.find(i)] = True
    key_members: dict[str, list[int]] = defaultdict(list)
    for i, key in enumerate(keys):
        if key and not junk[i]:
            key_members[key].append(i)
    blocks: dict[str, list[str]] = defaultdict(list)
    for key in sorted(key_members):
        blocks[block_key(key)].append(key)

    # Best score per candidate firm, collected over ALL spellings of a name-only firm, so a
    # firm is attached once or not at all (never to two firms through two spellings).
    candidates: dict[int, dict[int, float]] = defaultdict(dict)
    for block in blocks.values():
        if len(block) < 2:
            continue
        for key in block:
            root = uf.find(key_members[key][0])
            if has_id[root]:
                continue  # only name-only firms are attached by fuzzy matching
            for other in block:
                other_root = uf.find(key_members[other][0])
                if other == key or other_root == root:
                    continue
                score = similar(key, other)
                if score >= threshold and score > candidates[root].get(other_root, 0.0):
                    candidates[root][other_root] = score
    attach: list[tuple[int, int]] = []
    ambiguous: set[int] = set()
    for root in sorted(candidates):
        ranked = sorted(candidates[root].items(), key=lambda kv: (-kv[1], kv[0]))
        if len(ranked) == 1 or ranked[0][1] - ranked[1][1] >= margin:
            attach.append((root, ranked[0][0]))
        else:
            ambiguous.add(root)
    pre_root = [uf.find(i) for i in range(n)]
    attached = {root for root, _ in attach}
    for root, target in attach:
        uf.union(root, target)
    roots = [uf.find(i) for i in range(n)]
    for i in range(n):
        if pre_root[i] in attached:
            rule[i] = "fuzzy"
        elif pre_root[i] in ambiguous:
            rule[i] = "ambiguous"
    firm_ids = _firm_ids(mentions, roots)
    return Resolution(firm_of=[firm_ids[r] for r in roots], rule_of=rule, root_of=roots)


def _firm_ids(mentions: Sequence[Mention], roots: list[int]) -> dict[int, str]:
    """Stable firm id per cluster: hash of the cluster's smallest (name key, source) pair."""
    smallest: dict[int, str] = {}
    for i, root in enumerate(roots):
        label = f"{mentions[i].name_key}|{mentions[i].source}|{mentions[i].id_value or ''}"
        if root not in smallest or label < smallest[root]:
            smallest[root] = label
    return {
        root: "F" + hashlib.sha256(label.encode("utf-8")).hexdigest()[:10]
        for root, label in smallest.items()
    }
