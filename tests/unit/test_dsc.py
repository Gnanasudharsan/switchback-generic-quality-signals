"""FDA Drug Safety Communication listing parsers and the DSC title ingredient-matching rule.

HTML fixtures are trimmed copies of the structures on the live DSC index and on the archived
per-year pages (two layouts: ``M-D-YYYY: <a>`` from 2013, ``<a> MM/DD/YYYY`` in 2012).
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pytest

from switchback.backtest.dsc_match import ingredients_named, match_titles
from switchback.ingest.sources import dsc

ARCHIVE = "https://web.archive.org/web/20260114214202/https://www.fda.gov"

INDEX_HTML = """
<html><body><article>
<table class="table" summary="Drug Safety Communications">
<thead><tr><th scope="col">Date</th><th scope="col">Title</th></tr></thead>
<tbody>
<tr><td>9-12-2024</td><td><a href="/drugs/drug-safety-communications/fda-adds-warning-veozah"
 title="x">FDA adds warning about rare occurrence of serious liver injury with use of Veozah
 (fezolinetant)</a></td></tr>
<tr><td>9-1-21</td><td><a href="/drugs/drug-safety-and-availability/fda-requires-warnings-jak"
 >FDA requires warnings for JAK inhibitors</a></td></tr>
<tr><td>no date</td><td><a href="/drugs/x">Row without a date</a></td></tr>
</tbody></table>
<ul><li>Full <a href="https://web.archive.org/web/20260114214202/https://www.fda.gov/drugs/drug-safety-and-availability/drug-safety-communications">archived
 versions of Drug Safety Communications</a> published before 2020</li></ul>
</article></body></html>
"""

ARCHIVED_INDEX_HTML = """
<div role="main"><ul>
<li><a href="/web/20260114214202/https://www.fda.gov/drugs/drug-safety-and-availability/2013-drug-safety-communications">2013</a></li>
<li><a href="/web/20260114214202/https://www.fda.gov/drugs/drug-safety-and-availability/2012-drug-safety-communications">2012</a></li>
<li><a href="/web/20260114214202/https://www.fda.gov/drugs/drug-safety-and-availability/drug-alerts-and-statements">Alerts</a></li>
</ul></div>
"""

YEAR_2015_HTML = """
<nav><ul><li><a href="/web/20260108175902/https://www.fda.gov/drugs/drug-recalls">Recalls</a>
</li></ul></nav>
<div class="col-md-8" role="main">
<p><a class="btn" href="#current"><span>Current Drug Safety Communications</span></a></p>
<ul><li>12-16-2015: <a href="/web/20260108175902/https://www.fda.gov/drugs/drug-safety-and-availability/fda-eliminates-rems">FDA
 eliminates the REMS for rosiglitazone-containing diabetes medicines</a> </li>
<li>01-09-2015: <a href="/web/20260108175902/https://www.fda.gov/drugs/drug-safety-and-availability/pain-medicine-pregnancy/"
 >FDA has reviewed possible risks of pain medicine use during pregnancy</a> </li></ul>
</div>
"""

YEAR_2012_HTML = """
<div class="col-md-8" role="main"><p>&nbsp;</p><ul>
<li><a href="/web/20260117001101/https://www.fda.gov/drugs/drug-safety-and-availability/pradaxa">Pradaxa
 (dabigatran etexilate mesylate) should not be used in patients with mechanical prosthetic heart
 valves</a> 12/19/2012</li>
<li><a href="https://web.archive.org/web/20260115014303/http://wayback.archive-it.org/7993/20170112031636/http:/www.fda.gov/Drugs/DrugSafety/ucm349538.htm">Update
 for 2010 data</a> 04/26/2012</li>
</ul>
<h2>Resources For You</h2>
<ul><li><a href="/web/20260117001101/https://www.fda.gov/drugs/drug-safety-and-availability/drug-safety-communications">Drug
 Safety Communications</a></li></ul>
</div>
"""


# ----- parsing ---------------------------------------------------------------------------------


def test_index_table_rows_become_records() -> None:
    records = dsc.parse_index_table(INDEX_HTML, dsc.INDEX_URL)
    assert [r.date for r in records] == [dt.date(2024, 9, 12), dt.date(2021, 9, 1)]
    assert records[0].url == (
        "https://www.fda.gov/drugs/drug-safety-communications/fda-adds-warning-veozah"
    )
    assert records[0].title == (
        "FDA adds warning about rare occurrence of serious liver injury with use of Veozah "
        "(fezolinetant)"
    )
    assert records[0].source_page == dsc.INDEX_URL


def test_archive_link_and_year_links() -> None:
    archive = dsc.find_archive_link(INDEX_HTML)
    assert archive == f"{ARCHIVE}/drugs/drug-safety-and-availability/drug-safety-communications"
    links = dsc.parse_year_page_links(ARCHIVED_INDEX_HTML, archive)
    assert sorted(links) == [2012, 2013]
    assert (
        links[2012]
        == f"{ARCHIVE}/drugs/drug-safety-and-availability/2012-drug-safety-communications"
    )


def test_year_page_with_leading_dates() -> None:
    records = dsc.parse_year_page(YEAR_2015_HTML, "page-2015")
    assert [(r.date, r.url) for r in records] == [
        (
            dt.date(2015, 12, 16),
            "https://www.fda.gov/drugs/drug-safety-and-availability/fda-eliminates-rems",
        ),
        (
            dt.date(2015, 1, 9),
            "https://www.fda.gov/drugs/drug-safety-and-availability/pain-medicine-pregnancy",
        ),
    ]
    assert records[0].title.startswith("FDA eliminates the REMS for rosiglitazone-containing")


def test_year_page_with_trailing_dates_skips_undated_items() -> None:
    records = dsc.parse_year_page(YEAR_2012_HTML, "page-2012")
    assert [r.date for r in records] == [dt.date(2012, 12, 19), dt.date(2012, 4, 26)]
    # an Archive-It copy is mapped back to the original www.fda.gov URL
    assert records[1].url == "https://www.fda.gov/Drugs/DrugSafety/ucm349538.htm"
    # the date inside a title ("2010") is never taken as the listing date
    assert records[1].title == "Update for 2010 data"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("12-16-2015:", dt.date(2015, 12, 16)),
        ("9-1-21", dt.date(2021, 9, 1)),
        ("x 12/19/2012", dt.date(2012, 12, 19)),
        ("13-40-2015", None),
        ("no date", None),
    ],
)
def test_parse_listing_date(text: str, expected: dt.date | None) -> None:
    assert dsc.parse_listing_date(text) == expected


def test_dedupe_by_url_and_by_date_and_title() -> None:
    live = dsc.DscRecord(
        title="FDA warns about X",
        date=dt.date(2021, 1, 5),
        url="https://www.fda.gov/a",
        source_page="i",
    )
    moved = live.model_copy(update={"url": "https://www.fda.gov/b", "title": "FDA warns about X "})
    same_url = live.model_copy(update={"title": "Other title"})
    other = live.model_copy(update={"url": "https://www.fda.gov/c", "title": "Another DSC"})
    assert dsc.dedupe([live, moved, same_url, other]) == [live, other]


def test_coverage_by_year_counts_outside_range() -> None:
    records = [
        dsc.DscRecord(title=str(y), date=dt.date(y, 6, 1), url=str(y), source_page="p")
        for y in (2011, 2012, 2012, 2024, 2025)
    ]
    coverage = dsc.coverage_by_year(records, 2012, 2024)
    assert coverage["per_year"]["2012"] == 2
    assert coverage["per_year"]["2024"] == 1
    assert coverage["before_2012"] == 1
    assert coverage["after_2024"] == 1


def test_ingest_writes_deduplicated_jsonl(tmp_path: Path) -> None:
    pages = {
        dsc.INDEX_URL: INDEX_HTML,
        f"{ARCHIVE}/drugs/drug-safety-and-availability/drug-safety-communications": (
            ARCHIVED_INDEX_HTML
        ),
        f"{ARCHIVE}/drugs/drug-safety-and-availability/2012-drug-safety-communications": (
            YEAR_2012_HTML
        ),
    }

    class FakeResponse:
        def __init__(self, text: str) -> None:
            self.text = text
            self.fetched_at_utc = "2026-01-01T00:00:00+00:00"
            self.from_cache = True

    class FakeClient:
        def __init__(self) -> None:
            self.policies: dict[str, object] = {}

        def get(self, url: str) -> FakeResponse:
            if url not in pages:
                raise dsc.FetchError(f"GET {url} failed: HTTP 404")
            return FakeResponse(pages[url])

    out = tmp_path / "dsc.jsonl"
    result = dsc.ingest_dsc(FakeClient(), output=out, first_year=2012, last_year=2013)  # type: ignore[arg-type]
    assert len(result.records) == 4
    assert [p["kind"] for p in result.pages.failed] == ["archived_year_2013"]
    assert result.year_pages_missing_from_archive == []
    assert dsc.read_dsc_jsonl(out)[0].date == dt.date(2012, 4, 26)


# ----- ingredient matching rule ----------------------------------------------------------------

SCOPE = [
    ("6809", "metformin"),
    ("40254", "valproate"),
    ("17767", "amlodipine"),
    ("52175", "losartan"),
    ("1191", "aspirin"),
    ("1037042", "dabigatran etexilate"),
    ("7984", "penicillin V"),
    ("10572", "thyroid (USP)"),
    ("3288", "dextroamphetamine"),
    ("10582", "levothyroxine"),
]

# (title, expected ingredient names); the same examples are listed in docs/dsc-matching-rule.md.
MATCHES = [
    ("FDA revises warnings regarding use of the diabetes medicine metformin", ["metformin"]),
    ("METFORMIN extended-release tablets: labeling update", ["metformin"]),
    ("Safety of metformin-containing medicines in kidney disease", ["metformin"]),
    ("Valproate Anti-seizure Products Contraindicated for Migraine Prevention", ["valproate"]),
    ("Pradaxa (dabigatran etexilate mesylate) should not be used", ["dabigatran etexilate"]),
    ("FDA warns about bleeding with antacid products containing aspirin", ["aspirin"]),
    ("Losartan potassium and amlodipine: two drugs in one title", ["amlodipine", "losartan"]),
    ("A review of metformin\u2019s effect on vitamin B12", ["metformin"]),
]
NON_MATCHES = [
    "Valproic acid and the risk of birth defects",  # different RxNorm name than "valproate"
    "Levamlodipine label change",  # name inside a longer word
    "Metformins and lactic acidosis",  # plurals are not handled
    "FDA warns about angiotensin II receptor blockers (ARBs) and sartan impurities",  # class
    "FDA strengthens warning that non-aspirin NSAIDs can cause heart attacks",  # "non-" form
    "Pradaxa (dabigatran) compared with another blood thinner",  # salt-qualified name absent
    "Penicillin allergy testing",  # "penicillin V" must appear as the whole phrase
    "FDA recommends thyroid monitoring in babies",  # "thyroid (USP)" is matched exactly
    "Amphetamine products and abuse",  # not the same ingredient as dextroamphetamine
    "Synthroid dosing errors",  # brand names are not matched
]


@pytest.mark.parametrize(("title", "names"), MATCHES)
def test_example_matches(title: str, names: list[str]) -> None:
    by_rxcui = dict(SCOPE)
    assert sorted(by_rxcui[rx] for rx in ingredients_named(title, SCOPE)) == sorted(names)


@pytest.mark.parametrize("title", NON_MATCHES)
def test_example_non_matches(title: str) -> None:
    assert ingredients_named(title, SCOPE) == []


def test_match_titles_lists_names_and_keeps_unmatched() -> None:
    rows = [
        {"url": "u1", "date": "2016-04-08", "title": "metformin in kidney disease"},
        {"url": "u2", "date": "2018-12-20", "title": "fluoroquinolone antibiotics and aorta"},
    ]
    result = match_titles(rows, SCOPE)
    assert result[0]["matched_rxcuis"] == ["6809"]
    assert result[0]["matched_names"] == ["metformin"]
    assert result[1]["matched_rxcuis"] == []
