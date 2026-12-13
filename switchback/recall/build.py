"""Build steps for the recall-response demo: catalog check, demo data, demo recall.

- ``build_catalog``: reads each study molecule's TE code from the Orange Book (public fact) and
  checks that the synthetic labeler codes appear in neither the NDC directory nor Medicaid SDUD.
  Writes ``sim/catalog/products.json`` and returns the check for ``results/recall/``.
- ``build_demo_data``: one simulated replicate (Phase 6 simulator, plan v1 settings, no defect,
  20,000 members, low churn, fixed seed) turned into synthetic records.
- ``run_demo``: a synthetic recall of one fictional product, the full response, and the outreach
  queue written as JSON lines under ``data/staged/recall/`` (git-ignored; regenerable).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

from switchback.provenance import REPO_ROOT
from switchback.recall.catalog import (
    CATALOG_PATH,
    STUDY_PRODUCTS,
    SYNTHETIC_LABELERS,
    build_products,
    load_catalog,
    synthetic_ndc,
)
from switchback.recall.outreach import translation_review_label
from switchback.recall.response import RecallRecord, respond
from switchback.recall.synthetic import DispensingData, from_replicate

STAGE = REPO_ROOT / "data" / "staged"
DEMO_DIR = STAGE / "recall"
DEMO_DATA = DEMO_DIR / "demo_dispensing.json"
QUEUE = DEMO_DIR / "outreach_queue.jsonl"
DEMO_SEED = 20261213
DEMO_MEMBERS = 20_000
DEMO_RECALL_WEEK = 60


def orange_book_te_codes() -> dict[str, dict[str, Any]]:
    """TE codes of approved generic (ANDA) oral tablets per study molecule and strength."""
    import pandas as pd

    ob = pd.read_parquet(STAGE / "orange_book" / "products.parquet")
    out: dict[str, dict[str, Any]] = {}
    for molecule, (ingredient, strength, form, _) in STUDY_PRODUCTS.items():
        rows = ob[
            (ob.ingredient == ingredient)
            & (ob.strength == strength)
            & (ob.dosage_form == form)
            & (ob.route == "ORAL")
            & (ob.appl_type == "A")
        ]
        codes = sorted({str(c) for c in rows.te_code.dropna()})
        if len(codes) != 1:
            raise RuntimeError(f"{molecule}: expected one TE code, found {codes}")
        out[molecule] = {"te_code": codes[0], "anda_products": len(rows)}
    return out


def labeler_check() -> dict[str, Any]:
    """Synthetic labeler codes must not be real labeler codes."""
    import pandas as pd

    ndc = pd.read_parquet(STAGE / "openfda_ndc" / "ndc_products.parquet", columns=["labeler_code"])
    real = set(ndc.labeler_code.astype(str).str.zfill(5))
    sdud = pd.read_parquet(STAGE / "sdud" / "ndc_year_totals.parquet", columns=["ndc11"])
    real |= set(sdud.ndc11.astype(str).str.zfill(11).str[:5])
    clashes = [code for code in SYNTHETIC_LABELERS if code in real]
    return {
        "synthetic_labeler_codes": list(SYNTHETIC_LABELERS),
        "real_labeler_codes_checked": len(real),
        "sources": ["openFDA NDC directory (ndc_products)", "Medicaid SDUD NDCs 2012-2025"],
        "clashes": clashes,
        "all_absent": not clashes,
    }


def build_catalog(path: Path = CATALOG_PATH) -> dict[str, Any]:
    te = orange_book_te_codes()
    check = labeler_check()
    if not check["all_absent"]:
        raise RuntimeError(f"synthetic labeler codes clash with real ones: {check['clashes']}")
    products = build_products({m: v["te_code"] for m, v in te.items()})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "note": "Synthetic catalog: fictional manufacturers, synthetic NDCs. TE codes are "
                "the Orange Book codes of approved generic tablets of the same ingredient and "
                "strength (public fact about the molecule), not about any fictional product.",
                "products": [p.model_dump() for p in products],
            },
            indent=2,
        )
        + "\n"
    )
    return {"orange_book_te_codes": te, "labeler_check": check, "products": len(products)}


def build_demo_data(path: Path = DEMO_DATA) -> DispensingData:
    from switchback.simulate import runner
    from switchback.simulate.dispensing import Defect, simulate
    from switchback.simulate.population import draw_cohort

    episodes, export_end, molecules = runner.base_population()
    rng = np.random.default_rng([DEMO_SEED, 7])
    cohort = draw_cohort(episodes, molecules, export_end, DEMO_MEMBERS, rng)
    rep = simulate(cohort, "low", Defect(None, None, 1.0), rng)
    data = from_replicate(rep)
    data.save(path)
    return data


def demo_recall() -> RecallRecord:
    return RecallRecord(
        recall_id="SYN-RCL-0001",
        ndcs=[synthetic_ndc(1, "metformin")],  # Mireva Pharma metformin (fictional)
        classification="Class II",
        initiation_week=DEMO_RECALL_WEEK,
        reason="synthetic demo recall (no real event)",
    )


def run_demo(data_path: Path = DEMO_DATA) -> dict[str, Any]:
    data = DispensingData.load(data_path)
    recall = demo_recall()
    response = respond(recall, data, load_catalog())
    DEMO_DIR.mkdir(parents=True, exist_ok=True)
    with QUEUE.open("w", encoding="utf-8") as handle:
        for item in response.outreach_queue:
            handle.write(item.model_dump_json() + "\n")
    languages: dict[str, int] = {}
    for item in response.outreach_queue:
        languages[item.language] = languages.get(item.language, 0) + 1
    english = [i.readability for i in response.outreach_queue if i.language == "en"]
    return {
        "caveat": response.caveat,
        "recall": recall.model_dump(),
        "data": {
            "members": len(data.members),
            "pharmacies": len(data.pharmacies),
            "fills": len(data.fills),
        },
        "affected_members": len(response.affected_members),
        "affected_pharmacies": len(response.affected_pharmacies),
        "alternatives": [p.model_dump() for p in response.alternatives],
        "time_to_list_seconds": response.time_to_list_seconds,
        "outreach_queue": {
            "items": len(response.outreach_queue),
            "status": sorted({i.status for i in response.outreach_queue}),
            "by_language": dict(sorted(languages.items())),
            "english_readability": english[0] if english else None,
            "translation_review": {
                lang: translation_review_label(lang) for lang in sorted(languages)
            },
            "sample": [i.model_dump() for i in response.outreach_queue[:2]],
        },
    }
