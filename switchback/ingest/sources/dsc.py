"""FDA Drug Safety Communications (DSCs): the dated list of DSC titles and links.

Used by the pre-registered sensitivity analysis SA3(b) (``docs/protocol.md`` Section 9), which
excludes events where FDA issued a drug safety communication naming the ingredient in the
window. Only the listing (date, title, link) is collected; the DSC pages themselves are not
downloaded.

Where FDA publishes the list
----------------------------
* The live index, ``/drugs/drug-safety-and-availability/drug-safety-communications``, is a
  table of recent DSCs (2020 onward, about 45 rows). Dates are written ``M-D-YYYY``.
* For older DSCs the index links ("Full archived versions of Drug Safety Communications") to a
  Wayback Machine snapshot of the earlier index. That snapshot links per-year pages
  (``/drugs/drug-safety-and-availability/<YEAR>-drug-safety-communications``), which are no
  longer served by www.fda.gov (HTTP 404) and are therefore read from the Wayback Machine,
  following the link FDA itself gives. Year pages list one DSC per ``<li>``: either
  ``M-D-YYYY: <a>title</a>`` (2013 onward) or ``<a>title</a> MM/DD/YYYY`` (2012 and earlier).

Politeness: every request goes through :class:`~switchback.ingest.http.PoliteClient`
(identifying User-Agent, robots.txt, per-host spacing, disk cache). www.fda.gov is spaced by
its robots.txt ``Crawl-delay`` or the project's longer default; web.archive.org (no robots.txt)
is spaced 5 seconds apart. FDA content is in the public domain.

Parsing functions take HTML text and return records, so they are unit-tested on saved snippets
without network access; :func:`ingest_dsc` does the fetching.
"""

from __future__ import annotations

import collections
import datetime as dt
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup, Tag
from pydantic import BaseModel

from switchback.ingest.http import FetchError, HostPolicy, PoliteClient, RobotsDisallowedError
from switchback.ingest.paths import raw_dir

FDA = "https://www.fda.gov"
INDEX_URL = f"{FDA}/drugs/drug-safety-and-availability/drug-safety-communications"
WAYBACK_HOST = "web.archive.org"
WAYBACK_POLICY = HostPolicy(min_interval_s=5.0, check_robots=True)
SOURCE = "fda_dsc"
FIRST_YEAR = 2012
LAST_YEAR = 2024

# "/web/20260114214202/https://www.fda.gov/..." -> group 1 is the snapshot, group 2 the original.
WAYBACK_PATH = re.compile(r"^(?:https?://web\.archive\.org)?/web/(\d{14})[a-z_]*/(https?://.+)$")
# Some year pages link FDA's older Archive-It copies, e.g.
# "http://wayback.archive-it.org/7993/20170112031636/http:/www.fda.gov/Drugs/DrugSafety/x.htm".
ARCHIVE_IT_PATH = re.compile(r"^https?://wayback\.archive-it\.org/\d+/\d{14}/(https?:/+.+)$")
YEAR_PAGE_PATH = re.compile(
    r"/drugs/drug-safety-and-availability/(\d{4})-drug-safety-communications"
)
# Years are usually four digits; one live-index row uses two ("9-1-21"), read as 20YY.
DASH_DATE = re.compile(r"\b(\d{1,2})-(\d{1,2})-(\d{4}|\d{2})\b")
SLASH_DATE = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4}|\d{2})\b")


class DscRecord(BaseModel):
    """One Drug Safety Communication as FDA lists it."""

    title: str
    date: dt.date  # the date FDA lists next to the title
    url: str  # absolute www.fda.gov URL of the DSC page
    source_page: str  # the listing page the record was read from (as requested)


# ----- pure parsing ---------------------------------------------------------------------------


def original_url(href: str) -> str:
    """Absolute www.fda.gov URL for a listing link, removing Wayback Machine prefixes.

    ``/web/<snapshot>/https://www.fda.gov/x`` and ``/x`` both become ``https://www.fda.gov/x``;
    an Archive-It copy (``wayback.archive-it.org/7993/<snapshot>/http:/www.fda.gov/x``) becomes
    ``https://www.fda.gov/x`` too.
    The scheme is forced to https and a trailing slash or fragment is dropped, so the same DSC
    linked from two pages gets the same URL.
    """
    href = href.strip()
    archived = WAYBACK_PATH.match(href)
    if archived:
        href = archived.group(2)
    archive_it = ARCHIVE_IT_PATH.match(href)
    if archive_it:
        href = re.sub(r"^(https?):/+", r"\1://", archive_it.group(1))
    absolute = urljoin(FDA + "/", href)
    parts = urlsplit(absolute)
    path = parts.path.rstrip("/") or "/"
    host = parts.netloc.lower()
    query = f"?{parts.query}" if parts.query else ""
    return f"https://{host}{path}{query}"


def parse_listing_date(text: str) -> dt.date | None:
    """First ``M-D-YYYY`` or ``MM/DD/YYYY`` date in ``text``; ``None`` if absent or invalid."""
    match = DASH_DATE.search(text) or SLASH_DATE.search(text)
    if not match:
        return None
    month, day, year = (int(group) for group in match.groups())
    if year < 100:
        year += 2000
    try:
        return dt.date(year, month, day)
    except ValueError:
        return None


def _clean(text: str) -> str:
    """Collapse whitespace (including non-breaking spaces) to single spaces."""
    return re.sub(r"\s+", " ", text.replace("\xa0", " ")).strip()


def _href(link: Tag) -> str | None:
    href = link.get("href")
    return href if isinstance(href, str) and href.strip() else None


def parse_index_table(html: str, source_page: str) -> list[DscRecord]:
    """Records from the live index table (columns: Date ``M-D-YYYY``, linked Title)."""
    soup = BeautifulSoup(html, "html.parser")
    records: list[DscRecord] = []
    for table in soup.find_all("table"):
        for row in table.find_all("tr"):
            cells = row.find_all("td")
            if len(cells) < 2:
                continue  # header row
            date = parse_listing_date(cells[0].get_text(" ", strip=True))
            link = cells[1].find("a")
            href = _href(link) if isinstance(link, Tag) else None
            if date is None or href is None or not isinstance(link, Tag):
                continue
            records.append(
                DscRecord(
                    title=_clean(link.get_text(" ")),
                    date=date,
                    url=original_url(href),
                    source_page=source_page,
                )
            )
    return records


def _main_content(soup: BeautifulSoup) -> Tag:
    main = soup.find(None, {"role": "main"}) or soup.find("article") or soup.body
    return main if isinstance(main, Tag) else soup


def parse_year_page(html: str, source_page: str) -> list[DscRecord]:
    """Records from a per-year DSC page: list items holding one link and one date.

    List items without a date (navigation, "Resources For You") are skipped. The date is
    looked for in the item's text outside the link, so a date inside a title is never used.
    """
    soup = BeautifulSoup(html, "html.parser")
    records: list[DscRecord] = []
    for item in _main_content(soup).find_all("li"):
        link = item.find("a")
        if not isinstance(link, Tag):
            continue
        href = _href(link)
        title = _clean(link.get_text(" "))
        outside_link = _clean(item.get_text(" ")).replace(title, " ", 1)
        date = parse_listing_date(outside_link)
        if href is None or date is None or not title:
            continue
        records.append(
            DscRecord(title=title, date=date, url=original_url(href), source_page=source_page)
        )
    return records


def find_archive_link(index_html: str) -> str | None:
    """The link FDA gives on the live index to the archived (pre-2020) DSC list."""
    soup = BeautifulSoup(index_html, "html.parser")
    for link in soup.find_all("a"):
        text = _clean(link.get_text(" ")).lower()
        href = _href(link)
        if href and "archived versions of drug safety communications" in text:
            return href
    return None


def parse_year_page_links(archive_html: str, archive_url: str) -> dict[int, str]:
    """Year -> absolute URL of each per-year page linked from the archived index."""
    soup = BeautifulSoup(archive_html, "html.parser")
    links: dict[int, str] = {}
    for link in soup.find_all("a"):
        href = _href(link)
        if href is None:
            continue
        match = YEAR_PAGE_PATH.search(href)
        if match:
            links.setdefault(int(match.group(1)), urljoin(archive_url, href))
    return links


def snapshot_timestamp(html: str) -> str | None:
    """The Wayback snapshot most links on an archived page point to (``YYYYMMDDhhmmss``).

    Requests for one snapshot time are redirected to the nearest capture; the links in the
    served page carry the capture actually returned.
    """
    stamps: list[str] = re.findall(r"/web/(\d{14})/", html)
    if not stamps:
        return None
    most_common, _count = collections.Counter(stamps).most_common(1)[0]
    return most_common


def normalized_title(title: str) -> str:
    """Lower-case title with punctuation and spacing removed, for duplicate detection."""
    return re.sub(r"[^a-z0-9]+", "", title.casefold())


def dedupe(records: list[DscRecord]) -> list[DscRecord]:
    """Drop repeated DSCs, keeping the first record seen.

    A record is a duplicate if its URL was already seen, or if a record with the same date and
    the same normalized title was already seen (FDA moved DSC pages from
    ``/drugs/drug-safety-and-availability/`` to ``/drugs/drug-safety-communications/``, so the
    live index and the archived year pages can link one DSC under two URLs).
    """
    seen_urls: set[str] = set()
    seen_keys: set[tuple[dt.date, str]] = set()
    kept: list[DscRecord] = []
    for record in records:
        key = (record.date, normalized_title(record.title))
        if record.url in seen_urls or key in seen_keys:
            continue
        seen_urls.add(record.url)
        seen_keys.add(key)
        kept.append(record)
    return kept


def coverage_by_year(
    records: list[DscRecord], first_year: int = FIRST_YEAR, last_year: int = LAST_YEAR
) -> dict[str, Any]:
    """Record counts per year in ``[first_year, last_year]`` plus counts before and after."""
    per_year = {str(year): 0 for year in range(first_year, last_year + 1)}
    before = after = 0
    for record in records:
        if record.date.year < first_year:
            before += 1
        elif record.date.year > last_year:
            after += 1
        else:
            per_year[str(record.date.year)] += 1
    return {"per_year": per_year, f"before_{first_year}": before, f"after_{last_year}": after}


# ----- fetching -------------------------------------------------------------------------------


@dataclass
class PageLog:
    """What happened to each listing page, for the coverage results file."""

    fetched: list[dict[str, Any]] = field(default_factory=list)
    failed: list[dict[str, Any]] = field(default_factory=list)


def _fetch(client: PoliteClient, url: str, kind: str, log: PageLog) -> str | None:
    """GET one listing page; record success or failure. Never raises for HTTP failures."""
    try:
        response = client.get(url)
    except (FetchError, RobotsDisallowedError) as exc:
        log.failed.append({"url": url, "kind": kind, "error": str(exc)})
        return None
    log.fetched.append(
        {
            "url": url,
            "kind": kind,
            "fetched_at_utc": response.fetched_at_utc,
            "from_cache": response.from_cache,
            "wayback_snapshot": snapshot_timestamp(response.text) if WAYBACK_HOST in url else None,
        }
    )
    return response.text


@dataclass
class DscIngestResult:
    """Deduplicated records plus the page log."""

    records: list[DscRecord]
    pages: PageLog
    year_pages_expected: list[int]
    year_pages_missing_from_archive: list[int]


def ingest_dsc(
    client: PoliteClient,
    output: Path | None = None,
    first_year: int = FIRST_YEAR,
    last_year: int = LAST_YEAR,
) -> DscIngestResult:
    """Fetch the live index and the archived per-year pages; write deduplicated JSONL.

    Records from the live index come first, so for a DSC listed in both places the live
    www.fda.gov record is kept. Pages that fail are logged, not retried beyond the client's
    own retries; the caller reports them.
    """
    client.policies.setdefault(WAYBACK_HOST, WAYBACK_POLICY)
    pages = PageLog()
    records: list[DscRecord] = []

    index_html = _fetch(client, INDEX_URL, "live_index", pages)
    archive_url: str | None = None
    if index_html is not None:
        records.extend(parse_index_table(index_html, INDEX_URL))
        archive_url = find_archive_link(index_html)
        for entry in pages.fetched:
            if entry["url"] == INDEX_URL:
                entry["n_records"] = len(records)
    if archive_url is None:
        pages.failed.append(
            {"url": INDEX_URL, "kind": "archive_link", "error": "no archive link found"}
        )

    year_links: dict[int, str] = {}
    if archive_url is not None:
        archive_html = _fetch(client, archive_url, "archived_index", pages)
        if archive_html is not None:
            year_links = parse_year_page_links(archive_html, archive_url)

    wanted = list(range(first_year, last_year + 1))
    missing = [year for year in wanted if year not in year_links]
    for year in wanted:
        if year not in year_links:
            continue
        url = year_links[year]
        html = _fetch(client, url, f"archived_year_{year}", pages)
        if html is None:
            continue
        year_records = parse_year_page(html, url)
        pages.fetched[-1]["n_records"] = len(year_records)
        pages.fetched[-1]["year"] = year
        if not year_records:
            # e.g. a rate-limit notice served with HTTP 200; delete its cache entry and re-run.
            pages.failed.append({"url": url, "kind": f"archived_year_{year}", "error": "0 records"})
        records.extend(year_records)

    kept = dedupe(records)
    destination = output or raw_dir(SOURCE) / "dsc.jsonl"
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8") as handle:
        for record in sorted(kept, key=lambda r: (r.date, r.url)):
            handle.write(json.dumps(record.model_dump(mode="json")) + "\n")
    return DscIngestResult(
        records=kept,
        pages=pages,
        year_pages_expected=wanted,
        year_pages_missing_from_archive=missing,
    )


def read_dsc_jsonl(path: Path) -> list[DscRecord]:
    """Read records written by :func:`ingest_dsc`."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return [DscRecord.model_validate_json(line) for line in lines if line.strip()]
