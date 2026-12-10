"""Firm resolution rules (switchback.identity.resolve) on toy mentions."""

from __future__ import annotations

from switchback.identity.mentions import Mention, letter_feis
from switchback.identity.resolve import resolve, similar


def m(source: str, name: str, id_type: str | None = None, id_value: str | None = None) -> Mention:
    return Mention(source, name, id_type, id_value)


def same(res, a: int, b: int) -> bool:  # type: ignore[no-untyped-def]
    return bool(res.firm_of[a] == res.firm_of[b])


def test_identifier_links_different_spellings() -> None:
    ms = [m("ndc_labeler", "Preferred Pharmaceuticals Inc.", "labeler_code", "68788"),
          m("ndc_labeler", "Preffered Pharmaceuticals", "labeler_code", "68788")]  # fmt: skip
    res = resolve(ms)
    assert same(res, 0, 1) and res.rule_of == ["identifier", "identifier"]
    assert not same(resolve(ms, use_identifiers=False), 0, 1)


def test_identifier_does_not_link_an_inconsistent_name() -> None:
    # A DUNS entered on another company's label must not merge the two companies.
    ms = [m("spl", "Preferred Pharmaceuticals Inc.", "duns", "791119022"),
          m("spl", "Preferred Pharmaceuticals", "duns", "791119022"),
          m("spl", "Aurobindo Pharma Limited", "duns", "791119022")]  # fmt: skip
    res = resolve(ms)
    assert same(res, 0, 1) and not same(res, 0, 2)


def test_junk_names_take_no_name_rule() -> None:
    ms = [m("ndc_labeler", "C", "labeler_code", "1"), m("ndc_labeler", "C", "labeler_code", "2"),
          m("ndc_labeler", "Tizanidine Hydrochloride", "labeler_code", "3"),
          m("ndc_labeler", "Tizanidine HCl Labs", "labeler_code", "4")]  # fmt: skip
    res = resolve(ms, junk_keys=frozenset({"TIZANIDINE HYDROCHLORIDE"}))
    assert not same(res, 0, 1)
    assert not same(res, 2, 3)


def test_name_exact_and_compact_rules() -> None:
    ms = [m("recall", "NorthStar Rx LLC"), m("recall", "NORTHSTAR RX LLC"),
          m("recall", "North Star Rx, LLC")]  # fmt: skip
    res = resolve(ms)
    assert same(res, 0, 1) and same(res, 1, 2)
    assert res.rule_of[2] == "name_compact"


def test_fuzzy_attaches_name_only_firm_to_a_unique_match() -> None:
    ms = [m("ndc_labeler", "Exelan Pharmaceuticals, Inc.", "labeler_code", "76282"),
          m("recall", "Exelan Pharmaceutical Inc")]  # fmt: skip
    res = resolve(ms, threshold=0.9)
    assert same(res, 0, 1) and res.rule_of[1] == "fuzzy"


def test_fuzzy_never_merges_two_firms_with_identifiers() -> None:
    ms = [m("ndc_labeler", "Example Pharmaceuticals", "labeler_code", "1"),
          m("ndc_labeler", "Example Pharmaceutical", "labeler_code", "2")]  # fmt: skip
    assert not same(resolve(ms, threshold=0.8), 0, 1)


def test_two_close_candidates_leave_the_name_unlinked_as_ambiguous() -> None:
    ms = [m("ndc_labeler", "Acme Pharma Labs", "labeler_code", "1"),
          m("ndc_labeler", "Acme Pharma Lab", "labeler_code", "2"),
          m("recall", "Acme Pharma Labz")]  # fmt: skip
    res = resolve(ms, threshold=0.85, margin=0.05)
    assert not same(res, 2, 0) and not same(res, 2, 1)
    assert res.rule_of[2] == "ambiguous"


def test_a_name_only_firm_never_bridges_two_firms_through_two_spellings() -> None:
    # The recall firm has two spellings joined by the compact rule. Each spelling is close to a
    # different labeler (0.966 and 0.963 at threshold 0.95). Attaching per spelling would merge
    # the two labelers; deciding per firm finds two candidates within the margin instead.
    ms = [m("ndc_labeler", "Zeta Gen Ericss", "labeler_code", "1"),
          m("ndc_labeler", "Zeta Genericsz", "labeler_code", "2"),
          m("recall", "Zeta Gen Erics"), m("recall", "Zeta Generics")]  # fmt: skip
    res = resolve(ms, threshold=0.95, margin=0.03)
    assert not same(res, 0, 1)
    assert same(res, 2, 3) and res.rule_of[2] == res.rule_of[3] == "ambiguous"


def test_numbers_must_agree() -> None:
    assert similar("PHARMA 1", "PHARMA 2") == 0.0
    assert similar("ACME LABS", "ACME LABS") == 1.0


def test_letter_fei_parsing() -> None:
    text = "Identify your response with FEI 1027735 and ATTN ... FEI Number: 3004567890."
    assert letter_feis(text) == {"1027735", "3004567890"}


def test_record_crosswalk_keeps_every_record_key() -> None:
    from switchback.identity.mentions import _collect
    from switchback.identity.pipeline import record_rows

    rows = [{"n": " Acme Inc ", "k": "R1"}, {"n": "Acme Inc", "k": "R2"}, {"n": "Beta", "k": "R2"}]
    mentions = _collect("recall", rows, lambda r: r["n"], lambda r: (None, None),
                        lambda r: r["k"])  # fmt: skip
    res = resolve(mentions)
    crosswalk = record_rows(mentions, res)
    assert [(r["record_key"], r["raw_name"]) for r in crosswalk] == [
        ("R1", "Acme Inc"),
        ("R2", "Acme Inc"),
        ("R2", "Beta"),
    ]
    assert crosswalk[0]["firm_id"] == crosswalk[1]["firm_id"] != crosswalk[2]["firm_id"]
