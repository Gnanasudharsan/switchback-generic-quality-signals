"""D-013 match audit: how openFDA matches each FAERS field, and what the raw bulk files contain.

Part 1 asks the API for the same value spelled different ways (case, spaces, punctuation).
Part 2 streams 4 bulk partitions (2004, 2012, 2019, 2025), one at a time through the polite
client, and counts raw values that differ from a target value only by case, spacing or
punctuation, plus the formats of coded fields. Writes ``results/faers_match_audit.json``.

Run: ``uv run python infra/audit/faers_match_audit.py <empty scratch dir>``
"""

from __future__ import annotations

import logging
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any

import ijson

from switchback.ingest.http import PoliteClient
from switchback.ingest.sources.faers import QUALITY_PTS
from switchback.ingest.sources.rxnorm import _read_staged
from switchback.provenance import REPO_ROOT, current_provenance, write_results

STUDY = ("acetaminophen", "ibuprofen", "diphenhydramine", "aspirin", "naproxen")
QUARTERS = ("2004q1", "2012q3", "2019q2", "2025q3")
EVENT_URL = "https://api.fda.gov/drug/event.json"
DATES = "receivedate:[20040101 TO 20251231]"


def loose(value: str) -> str:
    """Letters and digits only, case-folded: equal for values differing by case/space/punct."""
    return re.sub(r"[^a-z0-9]", "", value.casefold())


def api_total(client: PoliteClient, search: str) -> int:
    reply = client.get(EVENT_URL, {"search": search, "limit": 1}, ok_statuses=frozenset({200, 404}))
    return 0 if reply.status == 404 else int(reply.json()["meta"]["results"]["total"])


def probe_api(client: PoliteClient, maker: str) -> dict[str, dict[str, int]]:
    def sub(v: str) -> str:
        return f'patient.drug.openfda.substance_name.exact:("{v}") AND {DATES}'

    def mk(v: str) -> str:
        return f'patient.drug.openfda.manufacturer_name.exact:("{v}") AND {sub("ASPIRIN")}'

    def rx(v: str) -> str:
        return f'patient.reaction.reactionmeddrapt.exact:("{v}") AND {sub("ASPIRIN")}'

    cases = {
        "substance_name": {
            "ASPIRIN": sub("ASPIRIN"),
            "aspirin": sub("aspirin"),
            "leading space": sub(" ASPIRIN"),
            "trailing space": sub("ASPIRIN "),
            "trailing period": sub("ASPIRIN."),
        },
        "manufacturer_name": {
            "as listed": mk(maker),
            "lower case": mk(maker.lower()),
            "upper case": mk(maker.upper()),
            "punctuation removed": mk(re.sub(r"[,.'&]", "", maker)),
            "double space": mk(maker.replace(" ", "  ", 1)),
            "trailing space": mk(maker + " "),
        },
        "reactionmeddrapt": {
            "Drug ineffective": rx("Drug ineffective"),
            "drug ineffective": rx("drug ineffective"),
            "DRUG INEFFECTIVE": rx("DRUG INEFFECTIVE"),
            "leading space": rx(" Drug ineffective"),
            "trailing space": rx("Drug ineffective "),
            "double space": rx("Drug  ineffective"),
            "hyphen": rx("Drug-ineffective"),
        },
        "drugcharacterization": {
            "1": f"patient.drug.drugcharacterization:1 AND {sub('ASPIRIN')}",
            '"1"': f'patient.drug.drugcharacterization:"1" AND {sub("ASPIRIN")}',
        },
        "serious": {
            "1": f"serious:1 AND {sub('ASPIRIN')}",
            '"1"': f'serious:"1" AND {sub("ASPIRIN")}',
        },
        "primarysource.qualification": {
            "5": f"primarysource.qualification:5 AND {sub('ASPIRIN')}",
            '"5"': f'primarysource.qualification:"5" AND {sub("ASPIRIN")}',
        },
    }
    return {f: {label: api_total(client, q) for label, q in c.items()} for f, c in cases.items()}


def scan_partition(
    path: Path, subs: set[str], makers: set[str], stats: dict[str, Counter[str]]
) -> int:
    sub_loose = {loose(s): s for s in subs}
    maker_loose = {loose(m): m for m in makers}
    quality_fold = {t.casefold() for t in QUALITY_PTS}
    quality_loose = {loose(t) for t in QUALITY_PTS}
    records = 0
    with zipfile.ZipFile(path) as archive:
        for member in archive.namelist():
            with archive.open(member) as handle:
                for raw in ijson.items(handle, "results.item"):
                    records += 1
                    stats["serious"][repr(raw.get("serious"))] += 1
                    qual = (raw.get("primarysource") or {}).get("qualification")
                    stats["primarysource.qualification"][repr(qual)] += 1
                    date = raw.get("receivedate")
                    ok_date = isinstance(date, str) and re.fullmatch(r"\d{8}", date)
                    stats["receivedate format"]["YYYYMMDD" if ok_date else repr(date)] += 1
                    rid = raw.get("safetyreportid")
                    clean_id = isinstance(rid, str) and rid and rid == rid.strip()
                    stats["safetyreportid format"]["clean" if clean_id else repr(rid)] += 1
                    ver = raw.get("safetyreportversion")
                    is_digits = isinstance(ver, str) and ver.isdigit()
                    stats["safetyreportversion format"]["digits" if is_digits else repr(ver)] += 1
                    patient = raw.get("patient") or {}
                    for reaction in patient.get("reaction") or []:
                        term = reaction.get("reactionmeddrapt")
                        if not isinstance(term, str) or term in QUALITY_PTS:
                            continue
                        if term.casefold() in quality_fold:
                            stats["reaction: case-only variant (matched since D-013)"][term] += 1
                        elif loose(term) in quality_loose:
                            stats["reaction: space/punctuation variant (API does not match)"][
                                repr(term)
                            ] += 1
                    for drug in patient.get("drug") or []:
                        stats["drugcharacterization"][repr(drug.get("drugcharacterization"))] += 1
                        openfda = drug.get("openfda") or {}
                        for name in openfda.get("substance_name") or []:
                            if name not in subs and loose(name) in sub_loose:
                                key = f"{name!r} ~ {sub_loose[loose(name)]!r}"
                                stats["substance: near-miss of a target"][key] += 1
                        for name in openfda.get("manufacturer_name") or []:
                            if name not in makers and loose(name) in maker_loose:
                                key = f"{name!r} ~ {maker_loose[loose(name)]!r}"
                                stats["manufacturer: near-miss of a target"][key] += 1
    return records


def main(scratch: Path) -> None:
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    scope = [
        r for r in _read_staged("rxnorm", "scope_ingredients") if r["ingredient_name"] in STUDY
    ]
    subs = {s for r in scope for s in r["substance_names"]}
    makers = {m for r in scope for m in r["manufacturer_names"]}
    aspirin = next(r for r in scope if r["ingredient_name"] == "aspirin")
    maker = "Lil' Drug Store Products, Inc."
    assert maker in aspirin["manufacturer_names"]
    client = PoliteClient()
    api = probe_api(client, maker)
    index = client.get("https://api.fda.gov/download.json").json()
    partitions = index["results"]["drug"]["event"]["partitions"]
    picks = []
    for quarter in QUARTERS:
        candidates = [p for p in partitions if f"/{quarter}/" in p["file"]]
        picks.append(min(candidates, key=lambda p: float(p["size_mb"])))
    stats: dict[str, Counter[str]] = {}
    for key in (
        "drugcharacterization",
        "serious",
        "primarysource.qualification",
        "receivedate format",
        "safetyreportid format",
        "safetyreportversion format",
        "reaction: case-only variant (matched since D-013)",
        "reaction: space/punctuation variant (API does not match)",
        "substance: near-miss of a target",
        "manufacturer: near-miss of a target",
    ):
        stats[key] = Counter()
    records = 0
    for part in picks:  # one at a time, never in parallel
        path = scratch / Path(part["file"]).name
        client.stream_to_file(part["file"], path)
        print(f"scanning {part['file']}", flush=True)
        records += scan_partition(path, subs, makers, stats)
        path.unlink()
    client.close()
    payload: dict[str, Any] = {
        "method": "D-013 match audit",
        "api_probe": {"manufacturer_used": maker, "totals": api},
        "raw_scan": {
            "partitions": [p["file"] for p in picks],
            "records": records,
            "target_substances": len(subs),
            "target_manufacturers": len(makers),
            "fields": {
                k: {"distinct": len(c), "counts": dict(c.most_common(25))} for k, c in stats.items()
            },
        },
    }
    write_results(
        REPO_ROOT / "results" / "faers_match_audit.json",
        payload,
        current_provenance(
            source_versions={
                "openfda drug/event bulk export": index["meta"]["export_date"]
                if "export_date" in index.get("meta", {})
                else "see partitions"
            }
        ),
    )
    for k, c in stats.items():
        print(f"{k}: {len(c)} distinct; top {c.most_common(6)}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
