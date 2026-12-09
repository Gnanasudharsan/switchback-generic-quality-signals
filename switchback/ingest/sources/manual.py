"""Sources that cannot be fetched by script, read from files the owner saved in a browser.

* **FDA inspection classifications.** The FDA Data Dashboard serves its "Entire Inspections
  Dataset" through an embedded Qlik widget, with no stable file URL a script can request.
* **FDA import alerts.** ``www.accessdata.fda.gov`` answers automated clients with an
  "abuse detection" page. Switchback never imitates a browser or works around bot detection, so
  these pages are saved by hand.

Drop the files in ``data/manual/<source>/`` (see ``docs/data-catalog.md`` for the exact steps).
Each file is hashed into the manifest like any downloaded file, with ``access = "manual"``.
"""

from __future__ import annotations

import datetime as dt
import re
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup
from pydantic import BaseModel

from switchback.ingest.common import IngestContext, clean_text, finish, parse_us_date
from switchback.ingest.manifest import SourceRecord, file_record
from switchback.ingest.paths import manual_dir
from switchback.ingest.validate import validate_and_stage

DATASET = "raw_fda"


class ManualFilesMissingError(RuntimeError):
    """The owner has not yet saved the files this source needs."""


def _normalize_header(text: Any) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(text or "").strip().lower()).strip("_")


# ----- inspection classifications ------------------------------------------------------------

INSPECTION_COLUMNS: dict[str, tuple[str, ...]] = {
    "fei_number": ("fei_number", "fei"),
    "legal_name": ("legal_name", "firm_name"),
    "city": ("city",),
    "state": ("state",),
    "zip": ("zip", "zip_code", "postal_code"),
    "country": ("country_area", "country"),
    "fiscal_year": ("fiscal_year",),
    "inspection_id": ("inspection_id",),
    "posted_citations": ("posted_citations",),
    "inspection_end_date": ("inspection_end_date",),
    "classification": ("classification",),
    "project_area": ("project_area",),
    "product_type": ("product_type",),
    "additional_details": ("additional_details",),
    "fmd_145_date": ("fmd_145_date", "fmd145_date"),
}
REQUIRED_INSPECTION = ("fei_number", "legal_name", "inspection_end_date", "classification")


class Inspection(BaseModel):
    """One FDA inspection with its final classification (NAI, VAI or OAI)."""

    inspection_id: str | None
    fei_number: str
    legal_name: str
    city: str | None
    state: str | None
    zip: str | None
    country: str | None
    fiscal_year: int | None
    inspection_end_date: dt.date
    classification: str
    classification_code: str | None  # NAI | VAI | OAI, parsed from the classification text
    project_area: str | None
    product_type: str | None
    posted_citations: str | None
    additional_details: str | None
    fmd_145_date: dt.date | None  # date FDA sent the classification letter, where given


def _as_date(value: Any) -> dt.date | None:
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    return parse_us_date(value) or _iso_date(value)


def _iso_date(value: Any) -> dt.date | None:
    match = re.fullmatch(r"\s*(\d{4})-(\d{2})-(\d{2}).*", str(value or ""))
    return dt.date(*(int(g) for g in match.groups())) if match else None


def _classification_code(text: str | None) -> str | None:
    match = re.search(r"\b(NAI|VAI|OAI)\b", text or "")
    if match:
        return match.group(1)
    lowered = (text or "").lower()
    for phrase, code in (
        ("no action indicated", "NAI"),
        ("voluntary action indicated", "VAI"),
        ("official action indicated", "OAI"),
    ):
        if phrase in lowered:
            return code
    return None


def inspection_rows(header: list[Any], data: list[tuple[Any, ...]]) -> list[dict[str, Any]]:
    """Map spreadsheet rows to ``Inspection`` dicts using tolerant header matching."""
    normalized = [_normalize_header(h) for h in header]
    position: dict[str, int] = {}
    for field, aliases in INSPECTION_COLUMNS.items():
        for alias in aliases:
            if alias in normalized:
                position[field] = normalized.index(alias)
                break
    missing = [f for f in REQUIRED_INSPECTION if f not in position]
    if missing:
        raise ValueError(f"inspection file is missing columns {missing}; header was {header}")

    def cell(row: tuple[Any, ...], field: str) -> Any:
        index = position.get(field)
        return row[index] if index is not None and index < len(row) else None

    rows = []
    for row in data:
        if not any(v is not None and str(v).strip() for v in row):
            continue
        classification = clean_text(cell(row, "classification"))
        year = clean_text(cell(row, "fiscal_year"))
        rows.append(
            {
                "inspection_id": clean_text(cell(row, "inspection_id")),
                "fei_number": clean_text(cell(row, "fei_number")),
                "legal_name": clean_text(cell(row, "legal_name")),
                "city": clean_text(cell(row, "city")),
                "state": clean_text(cell(row, "state")),
                "zip": clean_text(cell(row, "zip")),
                "country": clean_text(cell(row, "country")),
                "fiscal_year": int(float(year))
                if year and year.replace(".", "").isdigit()
                else None,
                "inspection_end_date": _as_date(cell(row, "inspection_end_date")),
                "classification": classification,
                "classification_code": _classification_code(classification),
                "project_area": clean_text(cell(row, "project_area")),
                "product_type": clean_text(cell(row, "product_type")),
                "posted_citations": clean_text(cell(row, "posted_citations")),
                "additional_details": clean_text(cell(row, "additional_details")),
                "fmd_145_date": _as_date(cell(row, "fmd_145_date")),
            }
        )
    return rows


def _read_xlsx(path: Path) -> tuple[list[Any], list[tuple[Any, ...]]]:
    """Header row and data rows of the first sheet whose header has an FEI column."""
    from openpyxl import load_workbook

    workbook = load_workbook(path, read_only=True, data_only=True)
    for sheet in workbook.worksheets:
        rows = sheet.iter_rows(values_only=True)
        for header in rows:
            if any(_normalize_header(h).startswith("fei") for h in header):
                return list(header), [tuple(r) for r in rows]
    raise ValueError(f"{path.name}: no sheet with an FEI Number header")


def ingest_inspections(ctx: IngestContext) -> SourceRecord:
    """Parse the hand-downloaded Data Dashboard inspections spreadsheet(s)."""
    source = "fda_inspections"
    paths = sorted(manual_dir(source).glob("*.xlsx"))
    if not paths:
        raise ManualFilesMissingError(
            f"save the Data Dashboard 'Entire Inspections Dataset' into {manual_dir(source)}"
        )
    rows: list[dict[str, Any]] = []
    for path in paths:
        header, data = _read_xlsx(path)
        rows.extend(inspection_rows(header, data))
    stage = validate_and_stage(source, "inspections", Inspection, rows)
    return finish(
        ctx,
        source,
        DATASET,
        [file_record(p, "https://datadashboard.fda.gov/oii/cd/inspections.htm") for p in paths],
        [stage],
        source_version="FDA Data Dashboard inspections dataset (manual download)",
        access="manual",
        notes=["Downloaded by hand: the dashboard export is a Qlik widget without a file URL."],
        descriptions={"inspections": "FDA inspection classifications (Data Dashboard)"},
    )


# ----- import alerts ---------------------------------------------------------------------------


class ImportAlertEntry(BaseModel):
    """One firm on an import alert's Red List, with the date it was published there."""

    import_alert: str
    alert_title: str | None
    firm_name: str
    address: str | None
    country: str | None
    date_published: dt.date | None
    fei_number: str | None  # not shown on the saved pages; kept for later enrichment
    source_file: str


ALERT_NUMBER = re.compile(r"Import Alert\s*#?\s*(\d{2}-\d{2,3})", re.IGNORECASE)
DATE_PUBLISHED = re.compile(r"Date Published\s*:?\s*(\d{1,2}/\d{1,2}/\d{4})", re.IGNORECASE)


def import_alert_rows(html: str, source_file: str) -> list[dict[str, Any]]:
    """Firms on one saved import-alert page (accessdata.fda.gov ``cms_ia`` layout).

    The Red List is a sequence of country headings (``div.center > h4``) and firm blocks
    (``div.div-info``). Each firm block holds the name (``div.div-name.floatleft``), the
    firm-level "Date Published" (``div.div-name.floatright``) and the address (``div.clear``).
    Product lines below a firm carry their own dates and are not rows here.
    """
    soup = BeautifulSoup(html, "html.parser")
    title = soup.find("h1") or soup.find("title")
    title_text = clean_text(title.get_text(" ", strip=True)) if title else None
    number = ALERT_NUMBER.search(title_text or "")
    rows: list[dict[str, Any]] = []
    country: str | None = None
    for element in soup.select("div.center h4, div.div-info"):
        if element.name == "h4":
            text = clean_text(element.get_text(" ", strip=True))
            # Section headings ("List of firms ...") are longer than country names.
            if text and not text.lower().startswith("list of"):
                country = text
            continue
        name_tag = element.select_one("div.div-name.floatleft")
        date_tag = element.select_one("div.div-name.floatright")
        address_tag = element.select_one("div.clear")
        name = clean_text(name_tag.get_text(" ", strip=True)) if name_tag else None
        if not name:
            continue
        published = DATE_PUBLISHED.search(date_tag.get_text(" ", strip=True)) if date_tag else None
        address = (
            re.sub(r"\s*,\s*", ", ", " ".join(address_tag.get_text(" ", strip=True).split()))
            if address_tag
            else None
        )
        rows.append(
            {
                "import_alert": number.group(1) if number else "unknown",
                "alert_title": title_text,
                "firm_name": name,
                "address": clean_text(address),
                "country": country,
                "date_published": parse_us_date(published.group(1)) if published else None,
                "fei_number": None,
                "source_file": source_file,
            }
        )
    return rows


def ingest_import_alerts(ctx: IngestContext) -> SourceRecord:
    """Parse import-alert pages saved by hand from accessdata.fda.gov."""
    source = "fda_import_alerts"
    paths = sorted(p for p in manual_dir(source).glob("*.htm*") if p.is_file())
    if not paths:
        raise ManualFilesMissingError(
            f"save the drug import-alert pages (see docs/data-catalog.md) into {manual_dir(source)}"
        )
    rows: list[dict[str, Any]] = []
    for path in paths:
        rows.extend(
            import_alert_rows(path.read_text(encoding="utf-8", errors="replace"), path.name)
        )
    stage = validate_and_stage(source, "red_list", ImportAlertEntry, rows)
    return finish(
        ctx,
        source,
        DATASET,
        [file_record(p, "https://www.accessdata.fda.gov/cms_ia/") for p in paths],
        [stage],
        source_version="accessdata.fda.gov import alert pages (manual save)",
        access="manual",
        notes=[
            "Saved by hand: accessdata.fda.gov blocks automated clients.",
            "Only firms currently on each alert's Red List are visible; firms already removed "
            "are not listed on the current page.",
            "The saved pages show no FEI numbers; firms are matched by name and address in "
            "Phase 3.",
        ],
        descriptions={"red_list": "Firms on drug import alerts with date published"},
    )
