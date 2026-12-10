"""Breakdown of the R-016.2 variant measurement, for the D-015 summary.

Reads the per-pair table written by ``switchback measure-name-variants``
(``data/identity/faers_variant_impact.parquet``) and writes
``results/faers_name_variants_breakdown.json``: how many pairs have spelling variants, the
direction and size of the change, and the ingredients and pairs with the largest absolute
change. Pairs are identified by ingredient and firm id only: these counts are a method
diagnostic, not a signal about any firm. Reports do not establish causation.

Run: ``uv run python infra/audit/faers_variant_breakdown.py``
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

import pyarrow.parquet as pq

from switchback.identity.pipeline import OUT_DIR
from switchback.provenance import REPO_ROOT, current_provenance, write_results

MATERIAL_REPORTS = 5  # a pair is "material" if either count reaches this
BIG_CHANGE = 0.10  # relative change, |firm-level - per-name| / max(per-name, 1)


def relative(row: dict[str, Any]) -> float:
    """Relative change from the per-name count to the firm-level count."""
    return (row["firm_level"] - row["current"]) / max(row["current"], 1)


def breakdown(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Summary counts over measured pairs (pairs whose query was too long are counted apart)."""
    measured = [r for r in rows if r["firm_level"] is not None]
    changed = [r for r in measured if r["firm_level"] != r["current"]]
    material = [r for r in measured if max(r["current"], r["firm_level"]) >= MATERIAL_REPORTS]
    big = [r for r in material if abs(relative(r)) >= BIG_CHANGE]
    by_ingredient: dict[str, dict[str, int]] = defaultdict(
        lambda: {"pairs": 0, "per_name": 0, "firm_level": 0, "abs_change": 0}
    )
    for r in measured:
        agg = by_ingredient[r["ingredient_name"]]
        agg["pairs"] += 1
        agg["per_name"] += r["current"]
        agg["firm_level"] += r["firm_level"]
        agg["abs_change"] += abs(r["firm_level"] - r["current"])
    top_ingredients = sorted(by_ingredient.items(), key=lambda kv: -kv[1]["abs_change"])[:10]
    top_pairs = sorted(changed, key=lambda r: -abs(r["firm_level"] - r["current"]))[:10]
    return {
        "pairs": len(rows),
        "pairs_firm_has_variant_spellings": sum(1 for r in rows if r["n_variant_names"]),
        "pairs_other_makers_have_variant_spellings": sum(
            1 for r in rows if r["n_other_variant_names"]
        ),
        "pairs_measured": len(measured),
        "pairs_query_too_long": len(rows) - len(measured),
        "pairs_changed": len(changed),
        "pairs_changed_down": sum(r["firm_level"] < r["current"] for r in changed),
        "pairs_changed_up": sum(r["firm_level"] > r["current"] for r in changed),
        "pairs_material": len(material),
        "pairs_material_change_10pct": len(big),
        "pairs_material_change_10pct_down": sum(relative(r) < 0 for r in big),
        "pairs_material_change_10pct_up": sum(relative(r) > 0 for r in big),
        "pairs_material_from_zero": sum(r["current"] == 0 for r in material),
        "pairs_material_to_zero": sum(r["firm_level"] == 0 for r in material),
        "reports_per_name": sum(r["current"] for r in measured),
        "reports_firm_level": sum(r["firm_level"] for r in measured),
        "reports_variant_only": sum(r["variant_only"] or 0 for r in measured),
        "reports_not_excluded": sum(r["not_excluded"] or 0 for r in measured),
        "top_ingredients_by_abs_change": [{"ingredient": k, **v} for k, v in top_ingredients],
        "top_pairs_by_abs_change": [
            {
                "ingredient": r["ingredient_name"],
                "firm_id": r["firm_id"],
                "per_name": r["current"],
                "firm_level": r["firm_level"],
                "variant_only": r["variant_only"],
                "not_excluded": r["not_excluded"],
                "n_exact_names": r["n_exact_names"],
                "n_variant_names": r["n_variant_names"],
            }
            for r in top_pairs
        ],
    }


def main() -> None:
    rows = pq.read_table(OUT_DIR / "faers_variant_impact.parquet").to_pylist()
    summary = {"method": "infra/audit/faers_variant_breakdown.py over R-016.2", **breakdown(rows)}
    path = REPO_ROOT / "results" / "faers_name_variants_breakdown.json"
    write_results(path, summary, current_provenance())
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
