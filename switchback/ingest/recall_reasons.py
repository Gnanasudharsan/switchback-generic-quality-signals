"""Recall-reason categories, implemented exactly as pre-registered (protocol-v1, Appendix A).

Matching is case-insensitive. Every matching category is stored; the *primary* category is the
first match in table order and is used only for subgroup labels. A record is excluded from the
backtest (protocol step 5) only when ``labeling / packaging text`` is its *only* category.
Changing any pattern here is a protocol deviation and must be logged in ``docs/deviations.md``.
"""

from __future__ import annotations

import re

OTHER = "other"
LABELING = "labeling / packaging text"

# (category, patterns) in the exact order of Appendix A. Plain substrings are escaped;
# patterns that the protocol writes as regular expressions are kept as written.
_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "nitrosamine impurity",
        (r"nitros", r"NDMA", r"NDEA", r"NMBA", r"NDIPA", r"NEIPA"),
    ),
    (
        "other impurity / degradant",
        (r"impurit", r"degradant", r"unknown peak", r"related compound"),
    ),
    ("dissolution", (r"dissolution",)),
    (
        "potency",
        (
            r"subpoten",
            r"superpoten",
            r"assay",
            r"potency",
            r"out of specification.*(assay|content)",
        ),
    ),
    ("content uniformity", (r"uniformity", r"content uniform", r"blend uniform")),
    (
        "contamination",
        (
            r"contamina",
            r"foreign (matter|material|substance|particle|tablet|capsule)",
            r"microbial",
            r"mold",
            r"particulate",
            r"cross-contam",
        ),
    ),
    (
        "physical defect",
        (r"broken", r"chipped", r"crack", r"split", r"oversized", r"thick", r"discolor", r"odor"),
    ),
    (
        "CGMP / manufacturing",
        (r"CGMP", r"cGMP", r"good manufacturing", r"manufacturing practice", r"stability"),
    ),
    (
        "mix-up / wrong product",
        (r"mix-?up", r"wrong (drug|tablet|capsule|strength|product)", r"commingl"),
    ),
    (
        LABELING,
        (
            r"label",
            r"mislabel",
            r"missing (information|lot|expir)",
            r"incorrect (expir|NDC|lot)",
            r"packag",
        ),
    ),
)

CATEGORY_ORDER: tuple[str, ...] = (*(name for name, _ in _RULES), OTHER)

_COMPILED: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (name, re.compile("|".join(f"(?:{p})" for p in patterns), re.IGNORECASE | re.DOTALL))
    for name, patterns in _RULES
)


def categorize(reason: str | None) -> list[str]:
    """All matching categories in table order; ``["other"]`` when nothing matches."""
    text = reason or ""
    matched = [name for name, pattern in _COMPILED if pattern.search(text)]
    return matched or [OTHER]


def primary_category(categories: list[str]) -> str:
    """The first category in table order (used for subgroup labels only)."""
    return categories[0] if categories else OTHER


def labeling_only(categories: list[str]) -> bool:
    """True when the record's only category is labeling/packaging text (protocol step 5)."""
    return categories == [LABELING]
