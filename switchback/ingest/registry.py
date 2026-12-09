"""The ordered list of sources ``switchback ingest`` runs.

Order matters: identity sources come first because later ingestors use them to decide what to
fetch (FAERS, SDUD and labels are restricted to the fetch scope that ``rxnorm`` derives from
recalls and the NDC directory). Manual sources come last.
"""

from __future__ import annotations

from collections.abc import Callable

from switchback.ingest.common import IngestContext
from switchback.ingest.manifest import SourceRecord
from switchback.ingest.sources import (
    faers,
    faers_bulk,
    fda_web,
    labels,
    manual,
    openfda_bulk,
    rxnorm,
    sdud,
)

Ingestor = Callable[[IngestContext], SourceRecord]

SOURCES: dict[str, Ingestor] = {
    "openfda_enforcement": openfda_bulk.ingest_enforcement,
    "openfda_ndc": openfda_bulk.ingest_ndc,
    "orange_book": fda_web.ingest_orange_book,
    "rxnorm": rxnorm.ingest_rxnorm,
    "sdud": sdud.ingest_sdud,
    "openfda_faers": faers.ingest_faers,
    "openfda_faers_bulk": faers_bulk.ingest_faers_bulk,  # only the API's query_too_long series
    "labels": labels.ingest_labels,
    "fda_warning_letters": fda_web.ingest_warning_letters,
    "fda_inspections": manual.ingest_inspections,
    "fda_import_alerts": manual.ingest_import_alerts,
}
