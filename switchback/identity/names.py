"""Firm-name normalization: the transparent rules used before any name is compared.

Two keys are derived from a raw firm name:

* ``name_key``: upper case; ``&`` read as ``AND``; apostrophes removed (``Reddy's`` -> ``REDDYS``);
  every other non-alphanumeric character becomes a space; spaces collapsed; a leading ``THE``
  and trailing legal-form words (``INC``, ``LLC``, ``LTD`` ...) removed.
* ``compact_key``: ``name_key`` without spaces, so ``NORTH STAR RX`` equals ``NORTHSTAR RX``.

Geography words such as ``USA`` are kept: they often separate a parent from its subsidiary.
"""

from __future__ import annotations

import re

# Legal-form words removed from the END of a name (repeatedly: "CO LTD", "PVT LTD", "S A").
LEGAL_FORMS = frozenset(
    {
        "AB", "AG", "BV", "CO", "COMPANY", "CORP", "CORPORATION", "GMBH", "INC", "INCORPORATED",
        "KG", "KK", "LIMITED", "LLC", "LLP", "LP", "LTD", "LTDA", "NV", "OY", "PLC", "PRIVATE",
        "PTE", "PTY", "PVT", "S", "SA", "SAS", "SL", "SPA", "SRL", "ULC", "A", "DE", "CV",
        "L", "C", "P", "R", "V",
    }
)  # fmt: skip
# Single letters ("S A", "L L C", "S DE R L DE C V") are only removed at the end, after a real word.

_APOSTROPHES = re.compile("['\u2019`]")  # straight, curly (U+2019) and grave
_NON_ALNUM = re.compile(r"[^A-Z0-9]+")


def name_key(raw: str | None) -> str:
    """Normalized form of a firm name (see module docstring); empty string for no name."""
    if not raw:
        return ""
    text = raw.upper().replace("&", " AND ")
    text = _APOSTROPHES.sub("", text)
    tokens = _NON_ALNUM.sub(" ", text).split()
    if tokens and tokens[0] == "THE" and len(tokens) > 1:
        tokens = tokens[1:]
    while len(tokens) > 1 and tokens[-1] in LEGAL_FORMS:
        tokens = tokens[:-1]
    return " ".join(tokens)


def compact_key(raw: str | None) -> str:
    """``name_key`` with the spaces removed."""
    return name_key(raw).replace(" ", "")


def block_key(key: str) -> str:
    """Blocking key for fuzzy comparison: the first token of ``name_key``.

    Two names are only compared if they share their first word. This keeps the fuzzy step
    fast and stops matches between firms that merely share a common later word.
    """
    return key.split(" ", 1)[0] if key else ""
