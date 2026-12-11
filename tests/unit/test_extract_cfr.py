"""21 CFR citation parsing and the category mapping (switchback.extract.cfr)."""

from __future__ import annotations

import re

from switchback.extract.cfr import (
    CATEGORIES,
    CATEGORY_MAP,
    Reference,
    letter_truth,
    lookup,
    parse_citations,
)
from switchback.provenance import REPO_ROOT


def fulls(text: str) -> list[str]:
    return [r.full for r in parse_citations(text)]


def test_single_charge_citation() -> None:
    refs = parse_citations("1. Your firm failed to investigate (21 CFR 211.192).")
    assert [(r.full, r.is_charge) for r in refs] == [("211.192", True)]


def test_variants_of_cfr_and_section_sign() -> None:
    assert fulls("(21 C.F.R. § 211.100(a))") == ["211.100(a)"]
    assert fulls("[21 CFR §§ 211.68]") == ["211.68"]
    assert fulls("(21CFR 211.22)") == ["211.22"]


def test_lists_and_bare_paragraphs() -> None:
    assert fulls("(21 CFR 211.84(d)(1) and 211.84(d)(2)).") == ["211.84(d)(1)", "211.84(d)(2)"]
    assert fulls("(21 CFR 211.84(d)(1) and (2)).") == ["211.84(d)(1)", "211.84(2)"]
    assert fulls("(21 CFR 211.63 and 211.100(a) and 211.67(a)).") == [
        "211.63", "211.100(a)", "211.67(a)"]  # fmt: skip
    assert fulls("(21 CFR 211.84(d)(1), 211.84(d)(2) and 211.110(c)).") == [
        "211.84(d)(1)", "211.84(d)(2)", "211.110(c)"]  # fmt: skip
    assert fulls("(21 CFR 211.84(d)(1) and 211.84 (d)(2)).") == ["211.84(d)(1)", "211.84(d)(2)"]


def test_list_stops_at_prose_and_closing_bracket() -> None:
    assert fulls("21 CFR 201.100(c)(2) and 201.115, because there are") == [
        "201.100(c)(2)", "201.115"]  # fmt: skip
    assert fulls("(21 CFR 211.165(a)) and 211.166 is") == ["211.165(a)"]
    assert fulls("(21 CFR 211.22). 4. Your firm") == ["211.22"]


def test_part_level_references_are_skipped() -> None:
    assert fulls("(see 21 CFR parts 210 and 211). Because") == []


def test_boilerplate_is_not_a_charge() -> None:
    text = "a consultant qualified as set forth in 21 CFR 211.34 to evaluate your operations"
    assert [r.is_charge for r in parse_citations(text)] == [False]


def test_most_specific_key_wins() -> None:
    assert lookup(Reference("211", "68", "(b)", True)).category == "data_integrity"
    assert lookup(Reference("211", "68", "(a)", True)).category == "equipment_cleaning"
    assert lookup(Reference("211", "68", "", True)).category == "data_integrity"
    assert lookup(Reference("201", "128", "", True)).category == "other"


def test_letter_truth_ambiguity_rule() -> None:
    text = (
        "1. ... (21 CFR 211.22(a)). 2. ... (21 CFR 211.198). 3. ... (21 CFR 211.188). "
        "We recommend a consultant as set forth in 21 CFR 211.34."
    )
    truth = letter_truth(text)
    assert truth.charge_sections == ("211.188", "211.198", "211.22(a)")
    assert truth.categories == {"quality_unit_oversight", "data_integrity"}
    # quality unit has a firm (unambiguous) citation, data integrity only an ambiguous one
    assert truth.ambiguous_only == {"data_integrity"}
    # alternatives of 211.198 (other) and 211.188 (process_validation)
    assert truth.alternatives == {"other", "process_validation"}


def test_mapping_uses_only_known_categories() -> None:
    for mapping in CATEGORY_MAP.values():
        assert mapping.category in CATEGORIES
        assert mapping.alternative is None or mapping.alternative in CATEGORIES
        assert mapping.alternative != mapping.category


def test_docs_table_matches_code() -> None:
    """Parity: docs/warning-letter-cfr-categories.md lists exactly CATEGORY_MAP, in order."""
    doc = (REPO_ROOT / "docs" / "warning-letter-cfr-categories.md").read_text()
    rows = re.findall(r"^\| `([^`]+)` \| ([^|]+) \| (\w+) \| (\w*) \|$", doc, flags=re.M)
    from_doc = [(k, subject.strip(), cat, alt or None) for k, subject, cat, alt in rows]
    from_code = [(k, m.subject, m.category, m.alternative) for k, m in CATEGORY_MAP.items()]
    assert from_doc == from_code


def test_repeated_cfr_in_list_and_see_prefix() -> None:
    refs = parse_citations("(21 CFR 211.22(a) and 21 CFR 211.22(d)). Next")
    assert [(r.full, r.is_charge) for r in refs] == [("211.22(a)", True), ("211.22(d)", True)]
    assert [r.is_charge for r in parse_citations("appropriate (see 21 CFR 211.160(b)).")] == [True]
    assert [r.is_charge for r in parse_citations("2 See also 21 CFR 211.84(d). 3")] == [False]
    assert [r.is_charge for r in parse_citations("(as required under 21 CFR 211.22) of")] == [
        False]  # fmt: skip
