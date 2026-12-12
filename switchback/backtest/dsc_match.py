"""Which scope ingredients a Drug Safety Communication (DSC) title names.

Used by sensitivity analysis SA3(b) (``docs/protocol.md`` Section 9) to find events where FDA
issued a DSC naming the ingredient in the window. The rule is applied to DSC **titles only**
and is deliberately simple, so anyone can re-check a match by reading the title.

The rule
--------
An ingredient is named in a title if its RxNorm ingredient name (``ingredient_name`` in
``stg_scope_ingredients``) occurs in the title as a whole word or whole phrase:

1. Both strings are Unicode-normalized (NFKC, so non-breaking spaces become spaces; curly
   apostrophes become straight) and compared case-insensitively.
2. The name must not be preceded or followed by a letter or digit. Any other character
   (space, punctuation, hyphen, apostrophe, parenthesis, start or end of title) is a boundary.
   Consequences, each intended:

   * "metformin" matches "Metformin", "(metformin)" and "metformin-containing medicines": a
     hyphenated compound still names the ingredient.
   * "metformin's" matches (the apostrophe is a boundary); this is the only possessive form
     handled, and it falls out of the boundary rule rather than a special case.
   * One exception: a name written right after "non-" is not matched. "non-aspirin
     nonsteroidal anti-inflammatory drugs" (a 2015 NSAID title) excludes aspirin rather than
     naming it as the subject; this is the only negation form found in the DSC titles.
   * "amlodipine" does not match "levamlodipine", "amphetamine" not "dextroamphetamine", and
     "metformin" not "metformins": plurals are not handled, because ingredient names are
     essentially never pluralized in titles while drug-class words ("statins") are, so
     ignoring plurals avoids class-level matches.
3. Multi-word names ("valproic acid", "dabigatran etexilate", "penicillin V") must appear as
   the whole phrase, with any run of whitespace between words. Hyphens inside a name
   ("omega-3") are matched literally.
4. The name is used exactly as RxNorm writes it. Nothing is removed: no salt words, no
   qualifiers such as "(USP)" or ", USP". So "dabigatran etexilate" is not matched by a title
   that says only "dabigatran", and "valproate" is not matched by "valproic acid" (or the
   reverse); they are different RxNorm names. Scope names are mostly base names
   ("levothyroxine", "losartan"), so a title naming a salt ("losartan potassium") still
   matches. Names carrying a pharmacopeial qualifier ("thyroid (USP)", "ergoloid mesylates,
   USP") are effectively never matched; for "thyroid (USP)" this is wanted, because "thyroid"
   in DSC titles is almost always the organ.

What is not matched
-------------------
* **Class-level DSCs** ("fluoroquinolone antibacterial drugs", "opioid pain medicines",
  "angiotensin II receptor blockers", "SGLT2 inhibitors", "statins") name no ingredient and do
  not match any ingredient unless an ingredient name also appears in the title.
* **Brand names** ("Chantix", "Neurontin") are not matched. Most DSC titles give the
  ingredient next to the brand; a title naming only a brand is missed.
* Only the title is read, not the DSC text or its list of affected products. A title that
  names an ingredient only as a comparator (e.g. "... Pradaxa (dabigatran) compared with
  warfarin") still counts as naming it; the rule does not judge what the DSC is about.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from typing import Any

APOSTROPHES = str.maketrans({"\u2019": "'", "\u2018": "'", "\u02bc": "'"})


def normalize(text: str) -> str:
    """NFKC-normalize, straighten apostrophes and case-fold ``text``."""
    return unicodedata.normalize("NFKC", text).translate(APOSTROPHES).casefold()


def name_pattern(ingredient_name: str) -> re.Pattern[str]:
    """Regex matching ``ingredient_name`` as a whole word or phrase (see the module rule)."""
    words = normalize(ingredient_name).split()
    phrase = r"\s+".join(re.escape(word) for word in words)
    # Not preceded by a letter/digit, not preceded by "non-", not followed by a letter/digit.
    return re.compile(rf"(?<![^\W_])(?<!non-){phrase}(?![^\W_])")


def ingredients_named(title: str, ingredients: Iterable[tuple[str, str]]) -> list[str]:
    """RxCUIs of the ingredients whose name appears in ``title``, in input order.

    ``ingredients`` holds ``(ingredient_rxcui, ingredient_name)`` pairs. Each RxCUI appears
    at most once in the result.
    """
    text = normalize(title)
    named: list[str] = []
    for rxcui, name in ingredients:
        if not name.strip() or rxcui in named:
            continue
        if name_pattern(name).search(text):
            named.append(rxcui)
    return named


def match_titles(
    dscs: Iterable[dict[str, Any]], ingredients: list[tuple[str, str]]
) -> list[dict[str, Any]]:
    """Apply :func:`ingredients_named` to each DSC (dicts with ``url``, ``date``, ``title``).

    Returns one entry per DSC with the matched RxCUIs and names (empty lists if none).
    """
    names = dict(ingredients)
    results = []
    for dsc in dscs:
        rxcuis = ingredients_named(str(dsc["title"]), ingredients)
        results.append(
            {
                "url": dsc["url"],
                "date": str(dsc["date"]),
                "title": dsc["title"],
                "matched_rxcuis": rxcuis,
                "matched_names": [names[rxcui] for rxcui in rxcuis],
            }
        )
    return results
