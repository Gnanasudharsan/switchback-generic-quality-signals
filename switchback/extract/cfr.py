"""Ground truth for warning-letter extraction: cited 21 CFR sections and their categories.

No language model is involved here. A warning letter lists each charge as a numbered statement
that ends with its legal citation in parentheses, for example
``1. Your firm failed to ... (21 CFR 211.192).`` Those parenthetical citations are the
**charge citations** used as ground truth. Citations elsewhere in the text are mostly boilerplate
(``... qualified as set forth in 21 CFR 211.34 ...`` recommends a consultant in almost every
letter; ``21 CFR parts 210 and 211`` restates the general CGMP requirement) and are recorded but
not used.

Parsing rules (all tested in ``tests/unit/test_extract_cfr.py``):

* A citation starts at ``21 CFR`` (with or without dots and spaces), optionally followed by
  ``§``/``§§``. Part-level references (``21 CFR part 211``) carry no section and are skipped.
* After the first section, a list continues through ``,``, ``and``, ``or``, ``&`` and ``;``:
  ``211.84(d)(1) and 211.84(d)(2)`` gives two references; a bare paragraph such as
  ``211.84(d)(1) and (2)`` or ``211.22(a) and (d)`` belongs to the previous section.
* Paragraphs keep their full path (``211.42(c)(10)(iv)``); a space before the paragraph
  (``211.84 (d)(2)``) is tolerated.
* A repeated ``21 CFR`` inside a list (``211.22(a) and 21 CFR 211.22(d)``) continues it.
* A citation is a **charge citation** when the ``21 CFR`` is immediately preceded (ignoring
  spaces) by ``(``, ``[``, ``(see`` or ``(see also``. Footnotes of the form ``See also 21 CFR``
  (in API letters, which charge under ICH Q7 rather than Part 211) are not charges.

The category of a reference comes from ``CATEGORY_MAP`` (documented, row for row, in
``docs/warning-letter-cfr-categories.md``; a parity test keeps the two equal). The most specific
key wins: ``211.68(b)`` before ``211.68``. A key's ``alternative`` names the other category a
reasonable reader could assign; such keys are **ambiguous**, and disagreements explained by them
are reported separately in the evaluation instead of being counted as errors (rule in
``LetterTruth``).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

CATEGORIES: tuple[str, ...] = (
    "data_integrity",
    "contamination_sterility",
    "testing_specifications",
    "equipment_cleaning",
    "process_validation",
    "quality_unit_oversight",
    "other",
)

_CFR = r"21\s*C\.?\s*F\.?\s*R\.?"
_SECTION = r"(?P<part>\d{1,4})\.(?P<section>\d{1,4})\s?(?P<para>(?:\([a-zA-Z0-9]{1,5}\))*)"
CITATION_START = re.compile(_CFR + r"\s*(?:§{1,2}\s*)?")
SECTION_AT = re.compile(r"(?:§{1,2}\s*)?" + _SECTION)
PARAGRAPH_AT = re.compile(r"(?P<para>(?:\([a-zA-Z0-9]{1,5}\))+)")
SEPARATOR_AT = re.compile(r"\s*(?:,\s*(?:and|or)?|\band\b|\bor\b|&|;)\s*")


@dataclass(frozen=True)
class Reference:
    """One cited section (with paragraph path, possibly empty) and where it was cited."""

    part: str
    section: str
    paragraph: str
    is_charge: bool

    @property
    def section_key(self) -> str:
        """``211.84``"""
        return f"{self.part}.{self.section}"

    @property
    def full(self) -> str:
        """``211.84(d)(1)``"""
        return self.section_key + self.paragraph


CHARGE_OPENER = re.compile(r"[(\[]\s*(?:see(?:\s+also)?\s*)?$", re.IGNORECASE)


def _is_charge(text: str, start: int) -> bool:
    """Whether the ``21 CFR`` at ``start`` follows ``(``, ``[``, ``(see`` or ``(see also``."""
    return CHARGE_OPENER.search(text[max(0, start - 20) : start]) is not None


def parse_citations(text: str) -> list[Reference]:
    """Every 21 CFR section reference in ``text``, in order of appearance (duplicates kept)."""
    refs: list[Reference] = []
    consumed = 0  # end of the last parsed list; a "21 CFR" inside it is not a new citation
    for start in CITATION_START.finditer(text):
        if start.start() < consumed:
            continue
        charge = _is_charge(text, start.start())
        pos = start.end()
        first = SECTION_AT.match(text, pos)
        if first is None:
            continue  # part-level reference ("21 CFR part 211"): no section
        part, section = first.group("part"), first.group("section")
        refs.append(Reference(part, section, first.group("para"), charge))
        pos = first.end()
        while True:
            sep = SEPARATOR_AT.match(text, pos)
            if sep is None:
                break
            after = sep.end()
            restart = CITATION_START.match(text, after)  # "... and 21 CFR 211.22(d)"
            if restart is not None:
                after = restart.end()
            nxt = SECTION_AT.match(text, after)
            if nxt is not None:
                part, section = nxt.group("part"), nxt.group("section")
                refs.append(Reference(part, section, nxt.group("para"), charge))
                pos = nxt.end()
                continue
            para = PARAGRAPH_AT.match(text, after)
            if para is not None:
                refs.append(Reference(part, section, para.group("para"), charge))
                pos = para.end()
                continue
            break
        consumed = pos
    return refs


@dataclass(frozen=True)
class Mapping:
    """Category of one CFR key, and the alternative category if the mapping is ambiguous."""

    category: str
    alternative: str | None
    subject: str


# Keep in the same order as docs/warning-letter-cfr-categories.md (parity test).
CATEGORY_MAP: dict[str, Mapping] = {
    # Part 211 Subpart B: organization and personnel
    "211.22": Mapping("quality_unit_oversight", None, "Quality control unit responsibilities"),
    "211.25": Mapping("quality_unit_oversight", "other", "Personnel qualifications, training"),
    "211.28": Mapping("contamination_sterility", "other", "Personnel responsibilities, gowning"),
    "211.34": Mapping("quality_unit_oversight", "other", "Consultants"),
    # Subpart C: buildings and facilities
    "211.42": Mapping("contamination_sterility", "equipment_cleaning", "Design and construction"),
    "211.44": Mapping("other", None, "Lighting"),
    "211.46": Mapping("contamination_sterility", None, "Ventilation, air filtration, heating"),
    "211.48": Mapping("contamination_sterility", None, "Plumbing, potable water"),
    "211.50": Mapping("contamination_sterility", None, "Sewage and refuse"),
    "211.52": Mapping("contamination_sterility", None, "Washing and toilet facilities"),
    "211.56": Mapping("contamination_sterility", "equipment_cleaning", "Sanitation"),
    "211.58": Mapping("equipment_cleaning", "contamination_sterility", "Building maintenance"),
    # Subpart D: equipment
    "211.63": Mapping("equipment_cleaning", None, "Equipment design, size and location"),
    "211.65": Mapping("equipment_cleaning", None, "Equipment construction"),
    "211.67": Mapping(
        "equipment_cleaning", "contamination_sterility", "Equipment cleaning and maintenance"
    ),
    "211.68": Mapping(
        "data_integrity", "equipment_cleaning", "Automatic, mechanical and electronic equipment"
    ),
    "211.68(a)": Mapping(
        "equipment_cleaning", "data_integrity", "Calibration and checking of automatic equipment"
    ),
    "211.68(b)": Mapping("data_integrity", None, "Computer and related system controls"),
    "211.72": Mapping("contamination_sterility", None, "Filters"),
    # Subpart E: components and drug product containers and closures
    "211.80": Mapping("testing_specifications", None, "Components: general requirements"),
    "211.82": Mapping("testing_specifications", None, "Receipt and storage of components"),
    "211.84": Mapping("testing_specifications", None, "Testing and approval of components"),
    "211.86": Mapping("testing_specifications", None, "Use of approved components"),
    "211.87": Mapping("testing_specifications", None, "Retesting of approved components"),
    "211.89": Mapping("testing_specifications", None, "Rejected components"),
    "211.94": Mapping(
        "testing_specifications", "contamination_sterility", "Drug product containers and closures"
    ),
    # Subpart F: production and process controls
    "211.100": Mapping("process_validation", None, "Written procedures; deviations"),
    "211.101": Mapping("process_validation", "testing_specifications", "Charge-in of components"),
    "211.103": Mapping("process_validation", None, "Calculation of yield"),
    "211.105": Mapping("equipment_cleaning", None, "Equipment identification"),
    "211.110": Mapping(
        "process_validation",
        "testing_specifications",
        "Sampling and testing of in-process materials",
    ),
    "211.111": Mapping("process_validation", None, "Time limitations on production"),
    "211.113": Mapping("contamination_sterility", None, "Control of microbiological contamination"),
    "211.115": Mapping("process_validation", None, "Reprocessing"),
    # Subpart G: packaging and labeling control
    "211.122": Mapping("other", None, "Materials examination and usage criteria"),
    "211.125": Mapping("other", None, "Labeling issuance"),
    "211.130": Mapping("other", None, "Packaging and labeling operations"),
    "211.132": Mapping("other", None, "Tamper-evident packaging"),
    "211.134": Mapping("other", None, "Drug product inspection"),
    "211.137": Mapping("testing_specifications", "other", "Expiration dating"),
    # Subpart H: holding and distribution
    "211.142": Mapping("other", None, "Warehousing procedures"),
    "211.150": Mapping("other", None, "Distribution procedures"),
    # Subpart I: laboratory controls
    "211.160": Mapping("testing_specifications", None, "Laboratory controls: general"),
    "211.165": Mapping("testing_specifications", None, "Testing and release for distribution"),
    "211.166": Mapping("testing_specifications", None, "Stability testing"),
    "211.167": Mapping(
        "contamination_sterility",
        "testing_specifications",
        "Special testing requirements (sterility, pyrogens)",
    ),
    "211.170": Mapping("testing_specifications", None, "Reserve samples"),
    "211.173": Mapping("testing_specifications", None, "Laboratory animals"),
    "211.176": Mapping("contamination_sterility", None, "Penicillin contamination"),
    # Subpart J: records and reports
    "211.180": Mapping("data_integrity", None, "Records: general requirements"),
    "211.182": Mapping("equipment_cleaning", "data_integrity", "Equipment cleaning and use log"),
    "211.184": Mapping(
        "data_integrity", "testing_specifications", "Component, container and labeling records"
    ),
    "211.186": Mapping("process_validation", "data_integrity", "Master production records"),
    "211.188": Mapping("data_integrity", "process_validation", "Batch production records"),
    "211.192": Mapping("quality_unit_oversight", None, "Production record review, investigations"),
    "211.194": Mapping("data_integrity", "testing_specifications", "Laboratory records"),
    "211.196": Mapping("other", None, "Distribution records"),
    "211.198": Mapping("quality_unit_oversight", "other", "Complaint files"),
    # Subpart K: returned and salvaged drug products
    "211.204": Mapping("other", None, "Returned drug products"),
    "211.208": Mapping("other", None, "Drug product salvaging"),
}
# Any other part or section (210 general, 212 PET drugs, 111 dietary supplements, 201 labeling,
# 207 registration, 310/314/330 approval and monographs, 820 devices, ...) maps to "other".
DEFAULT = Mapping("other", None, "Any other 21 CFR section")


def lookup(ref: Reference) -> Mapping:
    """Most specific mapping: paragraph key first, then section, then the default."""
    if ref.paragraph:
        first_paragraph = ref.paragraph[: ref.paragraph.index(")") + 1]
        key = ref.section_key + first_paragraph
        if key in CATEGORY_MAP:
            return CATEGORY_MAP[key]
    return CATEGORY_MAP.get(ref.section_key, DEFAULT)


@dataclass(frozen=True)
class LetterTruth:
    """Ground truth for one letter, with what mapping ambiguity can explain.

    * ``categories``: categories of the letter's charge citations.
    * ``ambiguous_only``: categories supported only by ambiguous citations. Missing one of
      them is attributed to mapping ambiguity, not counted as an error.
    * ``alternatives``: alternative categories of the letter's ambiguous citations. Predicting
      one of them (when it is not in ``categories``) is attributed to mapping ambiguity.
    """

    charge_sections: tuple[str, ...]
    categories: frozenset[str]
    ambiguous_only: frozenset[str]
    alternatives: frozenset[str]


def letter_truth(text: str) -> LetterTruth:
    """Ground-truth categories of one letter from its charge citations."""
    charges = [r for r in parse_citations(text) if r.is_charge]
    categories: set[str] = set()
    firm_support: set[str] = set()
    alternatives: set[str] = set()
    for ref in charges:
        mapping = lookup(ref)
        categories.add(mapping.category)
        if mapping.alternative is None:
            firm_support.add(mapping.category)
        else:
            alternatives.add(mapping.alternative)
    return LetterTruth(
        charge_sections=tuple(sorted({r.full for r in charges})),
        categories=frozenset(categories),
        ambiguous_only=frozenset(categories - firm_support),
        alternatives=frozenset(alternatives - categories),
    )
