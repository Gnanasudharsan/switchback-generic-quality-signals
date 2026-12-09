"""Sources published on www.fda.gov: the Orange Book and warning letters.

www.fda.gov's robots.txt sets ``Crawl-delay: 30`` for all agents; the polite client honors it,
so every request to this host is at least 30 seconds after the previous one. FDA content is in
the public domain (https://www.fda.gov/about-fda/about-website/website-policies).
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import re
import zipfile
from typing import Any

from bs4 import BeautifulSoup
from pydantic import BaseModel

from switchback.ingest.common import IngestContext, clean_text, finish, parse_us_date
from switchback.ingest.manifest import SourceRecord, file_record
from switchback.ingest.paths import raw_dir
from switchback.ingest.validate import validate_and_stage

DATASET = "raw_fda"
FDA = "https://www.fda.gov"

# ----- Orange Book ---------------------------------------------------------------------------

ORANGE_BOOK_URL = f"{FDA}/media/76860/download"


class OrangeBookProduct(BaseModel):
    """One row of the Orange Book ``products.txt`` (current edition)."""

    ingredient: str
    dosage_form: str | None
    route: str | None
    trade_name: str | None
    applicant: str | None
    applicant_full_name: str | None
    strength: str | None
    appl_type: str  # N (NDA) or A (ANDA)
    appl_no: str
    product_no: str
    application_number: str  # "NDA012345" / "ANDA012345", as openFDA writes it
    te_code: str | None
    approval_date: dt.date | None
    approval_date_text: str | None
    rld: bool | None
    rs: bool | None
    market_type: str | None  # RX, OTC, DISCN


def _ob_date(text: str | None) -> dt.date | None:
    if not text:
        return None
    try:
        return dt.datetime.strptime(text.strip(), "%b %d, %Y").date()
    except ValueError:
        return None  # e.g. "Approved Prior to Jan 1, 1982"


def orange_book_rows(products_txt: str) -> list[dict[str, Any]]:
    """Parse the tilde-delimited ``products.txt``."""
    reader = csv.DictReader(io.StringIO(products_txt), delimiter="~")
    rows = []
    for raw in reader:
        df_route = raw.get("DF;Route") or ""
        form, _, route = df_route.partition(";")
        appl_type = (raw.get("Appl_Type") or "").strip()
        appl_no = (raw.get("Appl_No") or "").strip()
        prefix = {"N": "NDA", "A": "ANDA"}.get(appl_type, appl_type)
        date_text = clean_text(raw.get("Approval_Date"))
        rows.append(
            {
                "ingredient": clean_text(raw.get("Ingredient")),
                "dosage_form": clean_text(form),
                "route": clean_text(route),
                "trade_name": clean_text(raw.get("Trade_Name")),
                "applicant": clean_text(raw.get("Applicant")),
                "applicant_full_name": clean_text(raw.get("Applicant_Full_Name")),
                "strength": clean_text(raw.get("Strength")),
                "appl_type": appl_type,
                "appl_no": appl_no,
                "product_no": (raw.get("Product_No") or "").strip(),
                "application_number": f"{prefix}{appl_no}",
                "te_code": clean_text(raw.get("TE_Code")),
                "approval_date": _ob_date(date_text),
                "approval_date_text": date_text,
                "rld": {"Yes": True, "No": False}.get((raw.get("RLD") or "").strip()),
                "rs": {"Yes": True, "No": False}.get((raw.get("RS") or "").strip()),
                "market_type": clean_text(raw.get("Type")),
            }
        )
    return rows


def ingest_orange_book(ctx: IngestContext) -> SourceRecord:
    """Download the current Orange Book data files and load the products table."""
    source = "orange_book"
    dest = raw_dir(source) / "EOBZIP.zip"
    if not dest.is_file():
        ctx.http.stream_to_file(ORANGE_BOOK_URL, dest)
    with zipfile.ZipFile(dest) as archive:
        names = archive.namelist()
        products = archive.read("products.txt").decode("latin-1")
        stamp = max(archive.getinfo(n).date_time for n in names)
    stage = validate_and_stage(source, "products", OrangeBookProduct, orange_book_rows(products))
    edition = "{:04d}-{:02d}-{:02d}".format(*stamp[:3])
    return finish(
        ctx,
        source,
        DATASET,
        [file_record(dest, ORANGE_BOOK_URL)],
        [stage],
        source_version=f"Orange Book data files dated {edition}",
        notes=[
            "Current edition only: TE codes are as of the snapshot, not as of each recall date.",
            "patent.txt and exclusivity.txt are kept in the raw zip but not loaded (unused).",
        ],
        descriptions={"products": "FDA Orange Book products (TE codes), current edition"},
    )


# ----- warning letters -----------------------------------------------------------------------

WL_PAGE = (
    "inspections-compliance-enforcement-and-criminal-investigations/"
    "compliance-actions-and-activities/warning-letters"
)
WL_AJAX = f"{FDA}/datatables/views/ajax"
WL_PAGE_SIZE = 1000
# Letters whose text is fetched: drug-quality letters (CGMP or adulteration) issued by CDER or
# by FDA's pharmaceutical quality operations divisions. Others are listed but not downloaded.
DRUG_QUALITY_OFFICE = re.compile(
    r"Center for Drug Evaluation and Research|Pharmaceutical Quality|CDER", re.IGNORECASE
)
DRUG_QUALITY_SUBJECT = re.compile(r"CGMP|Adulterated|Active Pharmaceutical", re.IGNORECASE)
CFR_CITATION = re.compile(r"21\s*C\.?F\.?R\.?\s*(?:§+\s*)?(\d{1,4})\.(\d{1,4})(?:\(([a-z0-9]+)\))?")


class WarningLetterListing(BaseModel):
    """One row of FDA's warning-letter listing."""

    letter_url: str
    company_name: str
    posted_date: dt.date | None
    letter_issue_date: dt.date | None
    issuing_office: str | None
    subject: str | None
    response_letter_url: str | None
    closeout_letter_url: str | None
    drug_quality: bool


def _ajax_params(start: int) -> dict[str, str]:
    dom_id = "switchback"
    return {
        "_drupal_ajax": "1",
        "_wrapper_format": "drupal_ajax",
        "pager_element": "0",
        "view_args": "",
        "view_base_path": f"{WL_PAGE}/datatables-data",
        "view_display_id": "warning_letter_solr_block",
        "view_dom_id": dom_id,
        "view_name": "warning_letter_solr_index",
        "view_path": f"/{WL_PAGE}",
        "draw": "1",
        "start": str(start),
        "length": str(WL_PAGE_SIZE),
    }


def _href(cell: str) -> str | None:
    link = BeautifulSoup(cell, "html.parser").find("a")
    href = link.get("href") if link else None
    if not isinstance(href, str) or not href:
        return None
    return href if href.startswith("http") else f"{FDA}{href}"


def _cell_text(cell: str) -> str | None:
    return clean_text(BeautifulSoup(cell, "html.parser").get_text(" ", strip=True))


def listing_row(cells: list[str]) -> dict[str, Any]:
    """Parse one DataTables row (posted, issued, company, office, subject, response, closeout)."""
    office = _cell_text(cells[3])
    subject = _cell_text(cells[4])
    return {
        "letter_url": _href(cells[2]),
        "company_name": _cell_text(cells[2]),
        "posted_date": parse_us_date(_cell_text(cells[0])),
        "letter_issue_date": parse_us_date(_cell_text(cells[1])),
        "issuing_office": office,
        "subject": subject,
        "response_letter_url": _href(cells[5]) if len(cells) > 5 else None,
        "closeout_letter_url": _href(cells[6]) if len(cells) > 6 else None,
        "drug_quality": bool(
            office
            and subject
            and DRUG_QUALITY_OFFICE.search(office)
            and DRUG_QUALITY_SUBJECT.search(subject)
        ),
    }


def fetch_listing(ctx: IngestContext) -> tuple[list[dict[str, Any]], int]:
    """All listing rows (paged 1000 at a time) and FDA's reported total."""
    rows: list[dict[str, Any]] = []
    start = 0
    total = None
    while total is None or start < total:
        page = ctx.http.get(WL_AJAX, _ajax_params(start)).json()
        total = int(page["recordsTotal"])
        rows.extend(listing_row(cells) for cells in page["data"])
        start += WL_PAGE_SIZE
        ctx.log(f"  listing: {len(rows)}/{total}")
    return rows, total


class WarningLetterText(BaseModel):
    """Full text of one drug-quality warning letter, with its cited 21 CFR sections."""

    letter_url: str
    company_name: str
    letter_issue_date: dt.date | None
    marcs_cms_number: str | None
    text: str
    cfr_sections: list[str]  # e.g. "211.192", "211.100(a)"
    n_chars: int


def letter_text(html: str) -> tuple[str, str | None]:
    """Readable text of a letter page (main content only) and its MARCS-CMS number."""
    soup = BeautifulSoup(html, "html.parser")
    main = soup.find("article") or soup.find(None, {"role": "main"}) or soup.body or soup
    for tag in main.find_all(["script", "style", "nav", "header", "footer"]):
        tag.decompose()
    text = re.sub(r"\n\s*\n+", "\n\n", main.get_text("\n", strip=True))
    marcs = re.search(r"MARCS-CMS\s*(\d+)", text)
    return text, marcs.group(1) if marcs else None


def cfr_sections(text: str) -> list[str]:
    """Distinct 21 CFR section citations, normalized like ``211.192`` or ``211.100(a)``."""
    found = set()
    for part, section, paragraph in CFR_CITATION.findall(text):
        found.add(f"{part}.{section}" + (f"({paragraph})" if paragraph else ""))
    return sorted(found)


def ingest_warning_letters(ctx: IngestContext) -> SourceRecord:
    """Warning-letter listing, plus full text of drug-quality letters (30 s per letter)."""
    source = "fda_warning_letters"
    listing, total = fetch_listing(ctx)
    stages = [validate_and_stage(source, "listing", WarningLetterListing, listing)]
    targets = [r for r in listing if r["drug_quality"] and r["letter_url"]]
    ctx.log(f"  {len(targets)} drug-quality letters to fetch (cached ones are skipped)")
    texts: list[dict[str, Any]] = []
    failures: list[str] = []
    for index, row in enumerate(targets, start=1):
        try:
            page = ctx.http.get(row["letter_url"])
        except Exception as exc:  # recorded and reported; the run continues
            failures.append(f"{row['letter_url']}: {exc}")
            continue
        text, marcs = letter_text(page.text)
        texts.append(
            {
                "letter_url": row["letter_url"],
                "company_name": row["company_name"],
                "letter_issue_date": row["letter_issue_date"],
                "marcs_cms_number": marcs,
                "text": text,
                "cfr_sections": cfr_sections(text),
                "n_chars": len(text),
            }
        )
        if index % 25 == 0:
            ctx.log(f"  letters: {index}/{len(targets)}")
    stages.append(validate_and_stage(source, "letter_text", WarningLetterText, texts))
    return finish(
        ctx,
        source,
        DATASET,
        [],
        stages,
        source_version=f"fda.gov listing, {total} letters reported",
        notes=[
            "The listing covers letters FDA currently posts; older letters live in FDA's web "
            "archive and are not included.",
            *(f"fetch failure: {f}" for f in failures),
        ],
        descriptions={
            "listing": "FDA warning-letter listing (all centers)",
            "letter_text": "Full text of CDER/pharmaceutical-quality CGMP letters",
        },
    )
