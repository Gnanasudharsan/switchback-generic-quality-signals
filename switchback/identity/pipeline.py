"""Phase 3 firm resolution, end to end: names, evaluation, resolution, results, BigQuery load.

Steps (``switchback resolve-firms``):

1. Fetch the manufacturer names openFDA reports per scope ingredient (cached count queries).
2. Build firm mentions from the staged Phase 2 tables plus those names.
3. Evaluate the name rules on the held-out identifier set; the fuzzy threshold is the one
   chosen on the dev half.
4. Resolve all mentions with that threshold.
5. Write ``results/entity_resolution.json`` and load ``raw_identity.firm_mentions``,
   ``raw_identity.firms``, ``raw_identity.faers_observed_names`` and
   ``raw_identity.record_firms`` (the record -> firm crosswalk the Dataform models use).
"""

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from switchback.identity.evaluate import evaluate
from switchback.identity.faers_names import observed_names
from switchback.identity.mentions import Mention, build_mentions
from switchback.identity.names import name_key
from switchback.identity.resolve import Resolution, resolve
from switchback.ingest import bq
from switchback.ingest.common import IngestContext
from switchback.ingest.paths import STAGED_DIR
from switchback.ingest.sources.rxnorm import _read_staged
from switchback.provenance import REPO_ROOT, current_provenance, write_results

DATASET = "raw_identity"
OUT_DIR = STAGED_DIR / "identity"


def junk_keys() -> frozenset[str]:
    """Name keys that are drug names (labelers are sometimes entered as the drug's name)."""
    keys: set[str] = set()
    for row in _read_staged("openfda_ndc", "ndc_products"):
        for value in [row["generic_name"], *(row["active_ingredient_names"] or [])]:
            if value:
                keys.add(name_key(value))
    return frozenset(keys)


def canonical_names(mentions: list[Mention], res: Resolution) -> dict[str, str]:
    """Display name per firm: the most-used NDC labeler spelling, else the most-used spelling."""
    best: dict[str, tuple[int, int, str]] = {}
    for m, firm in zip(mentions, res.firm_of, strict=True):
        rank = (1 if m.source == "ndc_labeler" else 0, m.n_records, m.raw_name)
        current = best.get(firm)
        if (
            current is None
            or (rank[0], rank[1]) > (current[0], current[1])
            or ((rank[0], rank[1]) == (current[0], current[1]) and rank[2] < current[2])
        ):
            best[firm] = rank
    return {firm: rank[2] for firm, rank in best.items()}


def mention_rows(mentions: list[Mention], res: Resolution) -> list[dict[str, Any]]:
    return [
        {
            "mention_id": f"{m.source}:{i:06d}",
            "source": m.source,
            "raw_name": m.raw_name,
            "name_key": m.name_key,
            "id_type": m.id_type,
            "id_value": m.id_value,
            "country": m.country,
            "n_records": m.n_records,
            "examples": list(m.examples),
            "firm_id": res.firm_of[i],
            "link_rule": res.rule_of[i],
        }
        for i, m in enumerate(mentions)
    ]


def record_rows(mentions: list[Mention], res: Resolution) -> list[dict[str, Any]]:
    """Record -> firm crosswalk: one row per distinct (source, record key, raw name).

    Record keys: ndc_labeler product NDC, spl set id, inspection id, warning-letter URL,
    recall number, import-alert number and Orange Book application number. A record can name
    several firms (an SPL lists many establishments; an import alert lists many firms), so the
    models join on (source, record key, raw name).
    """
    rows: dict[tuple[str, str, str], dict[str, Any]] = {}
    for i, m in enumerate(mentions):
        for key in m.record_keys:
            rows.setdefault(
                (m.source, key, m.raw_name),
                {
                    "source": m.source,
                    "record_key": key,
                    "raw_name": m.raw_name,
                    "mention_id": f"{m.source}:{i:06d}",
                    "firm_id": res.firm_of[i],
                    "link_rule": res.rule_of[i],
                },
            )
    return [rows[k] for k in sorted(rows)]


def firm_rows(mentions: list[Mention], res: Resolution) -> list[dict[str, Any]]:
    names = canonical_names(mentions, res)
    grouped: dict[str, list[Mention]] = defaultdict(list)
    for m, firm in zip(mentions, res.firm_of, strict=True):
        grouped[firm].append(m)
    rows = []
    for firm, members in sorted(grouped.items()):
        ids: dict[str, set[str]] = defaultdict(set)
        for m in members:
            if m.id_type and m.id_value:
                ids[m.id_type].add(m.id_value)
        sources = sorted({m.source for m in members})
        rows.append(
            {
                "firm_id": firm,
                "firm_name": names[firm],
                "n_mentions": len(members),
                "n_name_keys": len({m.name_key for m in members}),
                "sources": sources,
                "labeler_codes": sorted(ids["labeler_code"]),
                "fei_numbers": sorted(ids["fei"]),
                "duns_numbers": sorted(ids["duns"]),
            }
        )
    return rows


def coverage(mentions: list[Mention], res: Resolution) -> dict[str, Any]:
    """Per source: share of mentions (and records) whose firm is also named by another source."""
    sources_of: dict[str, set[str]] = defaultdict(set)
    for m, firm in zip(mentions, res.firm_of, strict=True):
        sources_of[firm].add(m.source)
    out: dict[str, Any] = {}
    by_source: dict[str, list[int]] = defaultdict(list)
    for i, m in enumerate(mentions):
        by_source[m.source].append(i)
    for source, idx in sorted(by_source.items()):
        linked = [i for i in idx if len(sources_of[res.firm_of[i]]) > 1]
        records = sum(mentions[i].n_records for i in idx)
        out[source] = {
            "mentions": len(idx),
            "mentions_linked_to_another_source": len(linked),
            "records": records,
            "records_linked_to_another_source": sum(mentions[i].n_records for i in linked),
            "link_rules": dict(Counter(res.rule_of[i] for i in idx)),
        }
    return out


def _write(table: str, rows: list[dict[str, Any]]) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / f"{table}.parquet"
    pq.write_table(pa.Table.from_pylist(rows), path)
    return path


def run(ctx: IngestContext) -> dict[str, Any]:
    scope = _read_staged("rxnorm", "scope_ingredients")
    ctx.log(f"  fetching FAERS manufacturer names for {len(scope)} ingredients")
    observed = observed_names(ctx, scope)
    mentions = build_mentions(_read_staged, sorted({r["manufacturer_name"] for r in observed}))
    junk = junk_keys()
    ctx.log(f"  {len(mentions)} mentions; evaluating name rules on held-out identifiers")
    evaluation = evaluate(mentions, junk)
    threshold = evaluation["chosen_threshold"]
    res = resolve(mentions, threshold=threshold, junk_keys=junk)

    m_rows = mention_rows(mentions, res)
    f_rows = firm_rows(mentions, res)
    firm_of_faers = {
        row["raw_name"]: row["firm_id"] for row in m_rows if row["source"] == "faers_manufacturer"
    }
    o_rows = [{**r, "firm_id": firm_of_faers.get(r["manufacturer_name"])} for r in observed]
    r_rows = record_rows(mentions, res)
    summary = {
        "method": "Phase 3 firm resolution (switchback/identity)",
        "mentions": len(mentions),
        "firms": len(f_rows),
        "fuzzy_threshold": threshold,
        "link_rules": dict(Counter(res.rule_of)),
        "coverage_by_source": coverage(mentions, res),
        "faers_observed_names": {
            "rows": len(o_rows),
            "distinct_names": len({r["manufacturer_name"] for r in o_rows}),
            "ingredients_truncated_at_1000": sorted(
                {r["ingredient_rxcui"] for r in o_rows if r["truncated"]}
            ),
        },
        "evaluation": evaluation,
    }
    write_results(REPO_ROOT / "results" / "entity_resolution.json", summary, current_provenance())
    if ctx.load:
        client = ctx.bigquery()
        bq.ensure_dataset(client, DATASET, "Firm entity resolution (Phase 3)")
        for table, rows, description in (
            ("firm_mentions", m_rows, "Every firm mention with its firm id and link rule"),
            ("firms", f_rows, "Resolved firms with identifiers and sources"),
            ("faers_observed_names", o_rows, "FAERS manufacturer names per ingredient, resolved"),
            ("record_firms", r_rows, "Source record -> firm crosswalk (record key, raw name)"),
        ):
            loaded = bq.load_parquet(client, _write(table, rows), DATASET, table, description)
            ctx.log(f"  loaded {loaded['table_id']}: {loaded['rows']} rows")
    else:
        outputs = {"firm_mentions": m_rows, "firms": f_rows, "faers_observed_names": o_rows,
                   "record_firms": r_rows}  # fmt: skip
        for table, rows in outputs.items():
            _write(table, rows)
    return summary
