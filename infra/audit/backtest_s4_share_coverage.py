"""Post-hoc diagnostic for D-026: units whose own product has no SDUD share series.

S4 compares a product's Medicaid market share in the detection quarters with its baseline
quarters. The analysis looks the product up by (firm_id, ingredient, dosage-form family). When the
market has units but that key has none, D-023 sets the share to 0, so a product with no SDUD
record under its firm id in quarters -8..-1 has a flat share of 0 and S4 can never fire, yet it is
counted as assessable ("no signal"). Controls are drawn only from firms with SDUD use, so this
happens almost only to events.

This script counts such units by role and firm resolution, and reports the S4 hit rate among
units that do have a share series. It is **descriptive and post hoc**: it was written after the
analysis-v1.1 results were read, it is not a pre-specified analysis, it changes no result, and no
conclusion of the backtest is drawn from it (D-026).

Inputs: ``results/backtest/units_primary.json`` (committed results) and the SDUD input the run
cached (``data/staged/backtest/queries/sdud.jsonl.gz``). Writes
``results/backtest_s4_share_coverage.json``.
Run: ``uv run python infra/audit/backtest_s4_share_coverage.py``
"""

from __future__ import annotations

import datetime as dt
import gzip
import json
from collections import Counter, defaultdict
from typing import Any

from switchback.backtest.run import SEEDS, snapshot_info
from switchback.backtest.units import quarter_index
from switchback.models import wilson
from switchback.provenance import REPO_ROOT, current_provenance, write_results

UNITS = REPO_ROOT / "results" / "backtest" / "units_primary.json"
SDUD_CACHE = REPO_ROOT / "data" / "staged" / "backtest" / "queries" / "sdud.jsonl.gz"
OUTPUT = REPO_ROOT / "results" / "backtest_s4_share_coverage.json"
QUARTERS = range(-8, 0)  # S4 baseline -8..-5 and detection -4..-1 (primary windows)


def share_keys() -> dict[tuple[str, str, str], set[int]]:
    """Quarters with a reported share per (firm, ingredient, family), keyed as in the analysis."""
    keys: dict[tuple[str, str, str], set[int]] = defaultdict(set)
    with gzip.open(SDUD_CACHE, "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            if row["firm_id"] and row["share"] is not None:
                key = (str(row["firm_id"]), str(row["ingredient_rxcui"]), str(row["family"]))
                keys[key].add(int(row["quarter_index"]))
    return keys


def main() -> None:
    keys = share_keys()
    units = json.loads(UNITS.read_text())["units"]
    table: Counter[tuple[str, str, str, str]] = Counter()
    with_series: dict[str, dict[str, int]] = {
        "event": {"hits": 0, "assessable": 0},
        "control": {"hits": 0, "assessable": 0},
    }
    for unit in units:
        q0 = quarter_index(dt.date.fromisoformat(unit["t0"]))
        quarters = keys.get((unit["firm_id"], unit["ingredient_rxcui"], unit["family"]), set())
        has_series = any(q0 + q in quarters for q in QUARTERS)
        resolved = not (unit["role"] == "event" and unit["signals"]["S5"]["fired"] is None)
        s4 = unit["signals"]["S4"]["fired"]
        table[
            (
                unit["role"],
                "resolved firm" if resolved else "unresolved firm",
                "own share series" if has_series else "no own share series",
                {True: "fired", False: "not fired", None: "not assessable"}[s4],
            )
        ] += 1
        if has_series and s4 is not None:
            with_series[unit["role"]]["assessable"] += 1
            with_series[unit["role"]]["hits"] += int(bool(s4))
    rates: dict[str, Any] = {}
    for role, counts in with_series.items():
        n = counts["assessable"]
        rates[role] = {
            **counts,
            "value": counts["hits"] / n if n else None,
            "wilson95": wilson(counts["hits"], n),
        }
    snapshot, versions = snapshot_info()
    payload = {
        "deviation": "D-026",
        "status": "post-hoc descriptive diagnostic; not pre-specified; changes no result; "
        "no backtest conclusion is drawn from it",
        "caveat": "Signals are for review, not evidence of a quality defect. No behavioral score "
        "is attached to any real manufacturer.",
        "quarters_checked": [QUARTERS.start, QUARTERS.stop - 1],
        "units_by_role_resolution_series_and_s4": [
            {
                "role": role,
                "firm": firm,
                "share_series": series,
                "s4": s4,
                "units": count,
            }
            for (role, firm, series, s4), count in sorted(table.items())
        ],
        "s4_hit_rate_among_units_with_own_share_series": rates,
    }
    write_results(
        OUTPUT,
        payload,
        current_provenance(data_snapshot_date=snapshot, source_versions=versions, seeds=SEEDS),
    )
    print(f"wrote {OUTPUT.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
