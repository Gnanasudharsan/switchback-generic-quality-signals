"""Source parsers against recorded fixtures (real responses, trimmed) and small hand cases."""

from __future__ import annotations

import csv
import datetime as dt
import json
from pathlib import Path

import pyarrow.parquet as pq
import pytest

from switchback.ingest.scope import is_single_oral_solid, record_in_period, scope_ingredients
from switchback.ingest.sources import faers, fda_web, labels, manual, openfda_bulk, rxnorm, sdud
from switchback.ingest.validate import validate_and_stage

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"


def load(name: str):
    return json.loads((FIXTURES / name).read_text())


# ----- openFDA bulk ----------------------------------------------------------------------------


def test_recall_rows_validate_and_extract_ndcs(tmp_path: Path) -> None:
    records = load("openfda_enforcement_sample.json")["results"]
    rows = [openfda_bulk.recall_row(r) for r in records]
    stage = validate_and_stage(
        "t", "enforcement", openfda_bulk.RecallRecord, rows, tmp_path / "rej", tmp_path
    )
    assert stage.rows_valid == 2 and stage.rows_rejected == 0
    annotated, plain = rows
    assert annotated["openfda_application_number"]
    assert isinstance(annotated["recall_initiation_date"], dt.date)
    assert plain["ndcs_in_text"], "NDC in product_description should be extracted"
    table = pq.read_table(stage.staged_path)
    assert table.schema.field("reason_categories").type.value_type == "string"


def test_ndc_regex_ignores_lot_numbers() -> None:
    text = "NDC 51991-817-01, Lot #: PK25110035-1, NDC: 0093-1234-56"
    assert openfda_bulk.NDC_IN_TEXT.findall(text) == ["51991-817-01", "0093-1234-56"]


def test_ndc_product_and_packages() -> None:
    (record,) = load("openfda_ndc_sample.json")["results"]
    product, packages = openfda_bulk.ndc_rows(record)
    assert product["labeler_code"] == product["product_ndc"].split("-")[0]
    assert product["marketing_category"] == "ANDA"
    assert packages and all(p["product_ndc"] == product["product_ndc"] for p in packages)


def test_validation_rejects_are_logged(tmp_path: Path) -> None:
    rows = [openfda_bulk.recall_row(r) for r in load("openfda_enforcement_sample.json")["results"]]
    rows[1]["recall_number"] = None
    stage = validate_and_stage(
        "t", "enforcement", openfda_bulk.RecallRecord, rows, tmp_path / "rej", tmp_path
    )
    assert (stage.rows_valid, stage.rows_rejected) == (1, 1)
    logged = [json.loads(line) for line in stage.rejected_path.read_text().splitlines()]
    assert logged[0]["errors"][0]["loc"] == ["recall_number"]


# ----- RxNorm and scope ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("ndc", "expected"),
    [
        ("51991-817-01", "51991081701"),  # 5-3-2
        ("0093-1234-56", "00093123456"),  # 4-4-2
        ("12345-6789-1", "12345678901"),  # 5-4-1
        ("51991-817", None),  # product-level
        ("00093123456", "00093123456"),
        ("1-2-3", None),
    ],
)
def test_normalize_ndc11(ndc: str, expected: str | None) -> None:
    assert rxnorm.normalize_ndc11(ndc) == expected


def test_concept_row_from_recorded_historystatus() -> None:
    row = rxnorm.concept_row("856460", load("rxnav_historystatus.json"))
    assert row["tty"] == "SCD"
    assert row["ingredient_names"] == ["propranolol"]
    assert row["active_ingredient_names"] == ["propranolol hydrochloride"]
    assert is_single_oral_solid(row)


def test_scope_keeps_single_oral_solids_only() -> None:
    concept = rxnorm.concept_row("856460", load("rxnav_historystatus.json"))
    combo = dict(concept, rxcui="999", is_multiple_ingredient=True, ingredient_rxcuis=["1", "2"])
    base = {
        "product_type": "Drugs",
        "classification": "Class II",
        "recall_initiation_date": dt.date(2019, 5, 1),
        "reason_labeling_only": False,
        "openfda_package_ndc": [],
        "openfda_product_ndc": [],
    }
    records = [
        dict(base, recall_number="A", ndcs_in_text=["51991-817-01"], openfda_rxcui=[]),
        dict(base, recall_number="B", ndcs_in_text=[], openfda_rxcui=["999"]),
        dict(base, recall_number="C", ndcs_in_text=[], openfda_rxcui=[]),
        dict(
            base,
            recall_number="D",
            ndcs_in_text=[],
            openfda_rxcui=["856460"],
            recall_initiation_date=dt.date(2013, 12, 31),
        ),
    ]
    ingredients, decisions = scope_ingredients(
        records, {"51991081701": {"856460"}}, {}, {"856460": concept, "999": combo}
    )
    assert ingredients == {"8787": "propranolol"}
    by_number = {d["recall_number"]: d["decision"] for d in decisions}
    assert by_number == {
        "A": "in scope",
        "B": "out of scope: not a single-ingredient tablet or capsule",
        "C": "unresolved: no NDC or RxCUI",
    }
    assert not record_in_period(records[3])


# ----- SDUD -----------------------------------------------------------------------------------


def test_sdud_rows_from_recorded_head() -> None:
    with (FIXTURES / "sdud_2014_head.csv").open(newline="") as handle:
        reader = csv.reader(handle)
        header = next(reader)
        rows = [sdud.sdud_row(fields) for fields in reader if len(fields) == 15]
    assert ",".join(header) == sdud.HEADER
    suppressed = next(r for r in rows if r["suppression_used"])
    assert suppressed["units_reimbursed"] is None
    shown = next(r for r in rows if not r["suppression_used"])
    assert shown["number_of_prescriptions"] and shown["ndc11"].isdigit()
    assert len(shown["ndc11"]) == 11


# ----- FAERS ----------------------------------------------------------------------------------


def test_faers_query_unique_attribution() -> None:
    query = faers.build_query(["LAMOTRIGINE"], "quality_serious", "Firm A", ["Firm B", "Firm C"])
    assert 'patient.drug.openfda.substance_name.exact:("LAMOTRIGINE")' in query
    assert "patient.drug.drugcharacterization:1" in query
    assert "serious:1" in query
    assert '"Drug ineffective"' in query and '"Product quality issue"' in query
    assert query.endswith(
        'AND NOT patient.drug.openfda.manufacturer_name.exact:("Firm B" OR "Firm C")'
    )


def test_faers_appendix_b_is_verbatim() -> None:
    assert len(faers.QUALITY_PTS) == 13
    assert faers.QUALITY_PTS[0] == "Drug ineffective"


# ----- fda.gov ------------------------------------------------------------------------------


def test_warning_letter_listing_row() -> None:
    payload = load("fda_warning_letters_ajax.json")
    row = fda_web.listing_row(payload["data"][0])
    assert row["letter_url"].startswith("https://www.fda.gov/inspections-compliance")
    assert isinstance(row["letter_issue_date"], dt.date)
    assert row["issuing_office"].startswith("Center for Drug Evaluation")
    assert row["drug_quality"] is False  # a telehealth misbranding letter, not CGMP


def test_cfr_sections_and_letter_text() -> None:
    html = (
        "<html><body><nav>menu</nav><article><p>MARCS-CMS 612345 — WARNING LETTER</p>"
        "<p>1. Your firm failed to ... (21 CFR 211.192).</p>"
        "<p>2. ... 21 C.F.R. § 211.100(a) and 21 CFR 211.192.</p></article></body></html>"
    )
    text, marcs = fda_web.letter_text(html)
    assert marcs == "612345" and "menu" not in text
    assert fda_web.cfr_sections(text) == ["211.100(a)", "211.192"]


def test_orange_book_rows() -> None:
    header = (
        "Ingredient~DF;Route~Trade_Name~Applicant~Strength~Appl_Type~Appl_No~Product_No~"
        "TE_Code~Approval_Date~RLD~RS~Type~Applicant_Full_Name"
    )
    line = (
        "METFORMIN HYDROCHLORIDE~TABLET;ORAL~METFORMIN HYDROCHLORIDE~ACME~500MG~A~012345~001~"
        "AB~Jan 2, 2003~No~No~RX~ACME PHARMA INC"
    )
    (row,) = fda_web.orange_book_rows(header + "\n" + line + "\n")
    assert row["application_number"] == "ANDA012345"
    assert row["te_code"] == "AB" and row["approval_date"] == dt.date(2003, 1, 2)
    assert (row["dosage_form"], row["route"]) == ("TABLET", "ORAL")


# ----- labels -----------------------------------------------------------------------------------


def test_spl_establishments_from_recorded_author_section() -> None:
    xml_text = (FIXTURES / "dailymed_spl_author.xml").read_text()
    rows = labels.establishments("179e31a7-9956-4fba-9e9a-2ca28d37d42b", xml_text)
    roles = {r["role"] for r in rows}
    assert roles == {"labeler", "registrant", "establishment"}
    labeler = next(r for r in rows if r["role"] == "labeler")
    assert labeler["name"] == "Breckenridge Pharmaceutical, Inc." and labeler["duns"]
    sites = [r for r in rows if r["role"] == "establishment"]
    assert any("MANUFACTURE" in r["operations"] for r in sites)


def test_label_role_lines() -> None:
    row = labels.label_row(
        {
            "id": "x",
            "set_id": "s",
            "openfda": {"route": ["ORAL"]},
            "package_label_principal_display_panel": [
                "NDC 1-2-3\nManufactured by: Acme Ltd, India\nDistributed by: Beta Inc, NJ"
            ],
        }
    )
    assert row["role_lines"] == ["Distributed by: Beta Inc, NJ", "Manufactured by: Acme Ltd, India"]


# ----- manual sources ---------------------------------------------------------------------------


def test_inspection_rows_tolerate_header_variants() -> None:
    header = [
        "FEI Number",
        "Legal Name",
        "Country/Area",
        "Fiscal Year",
        "Inspection End Date",
        "Classification",
        "Product Type",
        "Project Area",
    ]
    data = [
        (
            "3002807420",
            "Example Pharma Ltd",
            "India",
            2019,
            dt.datetime(2019, 3, 8),
            "Official Action Indicated (OAI)",
            "Drugs",
            "Drug Quality Assurance",
        ),
        (None, None, None, None, None, None, None, None),
    ]
    (row,) = manual.inspection_rows(header, data)
    assert row["classification_code"] == "OAI"
    assert row["inspection_end_date"] == dt.date(2019, 3, 8)
    assert row["fiscal_year"] == 2019


def test_inspection_rows_require_key_columns() -> None:
    with pytest.raises(ValueError, match="missing columns"):
        manual.inspection_rows(["Legal Name"], [])


def test_import_alert_rows_on_synthetic_layout() -> None:
    # Synthetic markup (accessdata.fda.gov cannot be fetched by script); the parser only relies
    # on the "Import Alert #", "FEI #" and "Date Published" labels.
    html = """<html><head><title>Import Alert 66-40</title></head><body>
    <h1>Import Alert # 66-40</h1>
    <h3>INDIA</h3>
    <div><b>Example Pharma Ltd</b><br/>Plot 1, Some Road<br/>FEI #: 3002807420<br/>
    Date Published : 04/15/2019<br/>Desc: All drugs</div>
    </body></html>"""
    (row,) = manual.import_alert_rows(html, "66-40.html")
    assert row["import_alert"] == "66-40"
    assert row["firm_name"] == "Example Pharma Ltd"
    assert row["fei_number"] == "3002807420"
    assert row["date_published"] == dt.date(2019, 4, 15)
