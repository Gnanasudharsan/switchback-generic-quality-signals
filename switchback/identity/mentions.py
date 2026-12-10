"""Firm mentions: every place a firm is named in the Phase 2 data, with its own identifiers.

A *mention* is one distinct (source, raw name, identifier) combination. Identifiers are attached
only when they belong to the named entity itself:

=====================  =====================================  ==============================
source                 name                                   identifier
=====================  =====================================  ==============================
ndc_labeler            NDC directory ``labeler_name``         ``labeler_code``
faers_manufacturer     openFDA ``manufacturer_name``          labeler codes of NDC products
                                                              whose openFDA manufacturer
                                                              name is exactly this string
spl                    SPL labeler/registrant/establishment   DUNS
inspection             inspection ``legal_name``              FEI
warning_letter         letter ``company_name``                FEI, when the letter text cites
                                                              exactly one FEI number
recall                 ``recalling_firm``                     none (product NDCs can belong to
                                                              a different labeler)
import_alert           Red List ``firm_name``                 none (pages show no FEI)
orange_book            ``applicant_full_name``                none
=====================  =====================================  ==============================

Inspections are limited to FEIs with at least one *Drugs* inspection: other FEIs (foods,
devices, tobacco) cannot be the drug firms this project studies.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Any

from switchback.identity.names import compact_key, name_key

FEI_IN_TEXT = re.compile(r"FEI(?:\s*(?:No\.?|Number|#|:))*\s*:?\s*(\d{7,10})")


@dataclass
class Mention:
    """One distinct (source, raw name, identifier) with how often it occurs."""

    source: str
    raw_name: str
    id_type: str | None = None
    id_value: str | None = None
    country: str | None = None
    n_records: int = 0
    examples: list[str] = field(default_factory=list)
    # Every record key (product NDC, inspection id, letter URL, recall number, ...) behind
    # the mention; used to write the record -> firm crosswalk the Dataform models join on.
    record_keys: list[str] = field(default_factory=list, repr=False, compare=False)

    @property
    def name_key(self) -> str:
        return name_key(self.raw_name)

    @property
    def compact_key(self) -> str:
        return compact_key(self.raw_name)


def _collect(
    source: str,
    rows: Iterable[dict[str, Any]],
    name: Callable[[dict[str, Any]], str | None],
    ident: Callable[[dict[str, Any]], tuple[str | None, str | None]],
    example: Callable[[dict[str, Any]], str | None],
    country: Callable[[dict[str, Any]], str | None] = lambda row: None,
) -> list[Mention]:
    """Group rows into mentions keyed by (raw name, identifier); keep up to 3 example keys.

    All record keys are kept in ``record_keys`` (the examples are only for reports).
    """
    grouped: dict[tuple[str, str | None, str | None], Mention] = {}
    for row in rows:
        raw = (name(row) or "").strip()
        if not raw:
            continue
        id_type, id_value = ident(row)
        key = (raw, id_type, id_value)
        mention = grouped.get(key)
        if mention is None:
            mention = Mention(source, raw, id_type, id_value, country(row))
            grouped[key] = mention
        mention.n_records += 1
        ex = example(row)
        if ex:
            mention.record_keys.append(ex)
        if ex and len(mention.examples) < 3 and ex not in mention.examples:
            mention.examples.append(ex)
    return sorted(grouped.values(), key=lambda m: (m.raw_name, m.id_value or ""))


def letter_feis(text: str | None) -> set[str]:
    """FEI numbers cited in a warning letter's text."""
    return set(FEI_IN_TEXT.findall(text or ""))


def build_mentions(
    read: Callable[[str, str], list[dict[str, Any]]],
    observed_faers_names: Iterable[str] = (),
) -> list[Mention]:
    """All firm mentions from the staged Phase 2 tables (``read(source, table)``).

    ``observed_faers_names`` adds the manufacturer names openFDA actually reports on FAERS
    reports (``faers_names.observed_names``) to the names of today's scope labelers.
    """
    ndc = read("openfda_ndc", "ndc_products")
    mentions = _collect(
        "ndc_labeler",
        ndc,
        lambda r: r["labeler_name"],
        lambda r: ("labeler_code", r["labeler_code"]),
        lambda r: r["product_ndc"],
    )

    codes_by_maker: dict[str, set[str]] = defaultdict(set)
    for row in ndc:
        for maker in row["openfda_manufacturer_name"] or []:
            codes_by_maker[maker].add(row["labeler_code"])
    scope = read("rxnorm", "scope_ingredients")
    makers = sorted(
        {m for row in scope for m in row["manufacturer_names"]} | set(observed_faers_names)
    )
    faers_rows: list[dict[str, str | None]] = []
    for maker in makers:
        codes = sorted(codes_by_maker.get(maker, set()))
        if not codes:
            faers_rows.append({"name": maker, "code": None})  # name with no NDC product today
        for code in codes:
            faers_rows.append({"name": maker, "code": code})
    mentions += _collect(
        "faers_manufacturer",
        faers_rows,
        lambda r: r["name"],
        lambda r: ("labeler_code", r["code"]) if r["code"] else (None, None),
        lambda r: None,
    )

    mentions += _collect(
        "spl",
        read("labels", "spl_establishments"),
        lambda r: r["name"],
        lambda r: ("duns", r["duns"]) if r["duns"] else (None, None),
        lambda r: r["set_id"],
    )

    inspections = read("fda_inspections", "inspections")
    drug_feis = {r["fei_number"] for r in inspections if r["product_type"] == "Drugs"}
    mentions += _collect(
        "inspection",
        (r for r in inspections if r["fei_number"] in drug_feis),
        lambda r: r["legal_name"],
        lambda r: ("fei", r["fei_number"]),
        lambda r: r["inspection_id"],
        lambda r: r["country"],
    )

    feis_by_url = {
        r["letter_url"]: letter_feis(r["text"]) for r in read("fda_warning_letters", "letter_text")
    }

    def letter_id(row: dict[str, Any]) -> tuple[str | None, str | None]:
        feis = feis_by_url.get(row["letter_url"], set())
        return ("fei", next(iter(feis))) if len(feis) == 1 else (None, None)

    mentions += _collect(
        "warning_letter",
        read("fda_warning_letters", "listing"),
        lambda r: r["company_name"],
        letter_id,
        lambda r: r["letter_url"],
    )

    mentions += _collect(
        "recall",
        read("openfda_enforcement", "enforcement"),
        lambda r: r["recalling_firm"],
        lambda r: (None, None),
        lambda r: r["recall_number"],
        lambda r: r["country"],
    )
    mentions += _collect(
        "import_alert",
        read("fda_import_alerts", "red_list"),
        lambda r: r["firm_name"],
        lambda r: (None, None),
        lambda r: r["import_alert"],
        lambda r: r["country"],
    )
    mentions += _collect(
        "orange_book",
        read("orange_book", "products"),
        lambda r: r["applicant_full_name"],
        lambda r: (None, None),
        lambda r: r["application_number"],
    )
    return mentions
