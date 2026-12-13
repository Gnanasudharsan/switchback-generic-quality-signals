"""Export results files to the site's JSON snapshots (``site/public/data/*.json``).

Only two kinds of data leave the repository's results files for the site:

- **public-data aggregates** from the Phase 5 backtest (hit rates, Δ, intervals, p-values,
  decisions, sensitivity-analysis conclusions, post-hoc analyses). No per-firm or per-event rows
  are exported here; real firms appear only in the event index, linked to FDA sources.
- **synthetic-demo** metrics from the Phase 6 simulation (fictional manufacturers only) and the
  Phase 7 recall demo.

Every number on the site is read from these files; the pages type no numbers by hand. Each file
carries the source results file, its git commit and a caveat. ``check_export`` refuses an export
that names a manufacturer outside the fictional list in synthetic data, or that lacks a caveat.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from switchback.provenance import REPO_ROOT
from switchback.simulate.config import MANUFACTURERS

RESULTS = REPO_ROOT / "results"
OUT_DIR = REPO_ROOT / "site" / "public" / "data"
SIGNAL_CAVEAT = "Signals are for review, not evidence of a quality defect."
FAERS_CAVEAT = "FAERS reports do not establish causation."
SYNTHETIC_CAVEAT = (
    "Synthetic data: Synthea members and fictional manufacturers only. Nothing here concerns a "
    "real manufacturer."
)
SIGNAL_NAMES = {
    "S1": "FAERS report count (ARIMA anomaly)",
    "S2": "FAERS quality-term disproportionality",
    "S3": "FAERS CUSUM",
    "S4": "Medicaid market-share drop",
    "S5": "Regulatory actions (warning letter, import alert, OAI inspection)",
    "Any": "Composite (any of S1-S5)",
}
METHOD_NAMES = {
    "b_self_controlled": "(b) Self-controlled ratio of ratios",
    "c_cox": "(c) Cox model vs concurrent manufacturers",
    "d_sequential": "(d) CUSUM / MaxSPRT vs baseline",
    "e_empirical_bayes": "(e) Empirical Bayes shrinkage",
    "composite": "Composite: (b), or (d) and (e) together",
}


def _load(path: Path) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(path.read_text())
    return data


def _source(path: Path, doc: dict[str, Any]) -> dict[str, Any]:
    prov = doc.get("provenance", {})
    return {
        "file": str(path.relative_to(REPO_ROOT)),
        "git_commit": prov.get("git_commit"),
        "git_tree_clean": prov.get("git_tree_clean"),
        "generated_at_utc": prov.get("generated_at_utc"),
    }


def _rate(entry: dict[str, Any]) -> dict[str, Any]:
    ci = entry.get("ci95") or entry.get("wilson95")
    return {"hits": entry["hits"], "n": entry["n"], "value": entry["value"], "ci95": ci}


def _signal_row(name: str, m: dict[str, Any], holm: dict[str, float]) -> dict[str, Any]:
    return {
        "signal": name,
        "label": SIGNAL_NAMES.get(name, name),
        "events": _rate(m["events"]),
        "controls": _rate(m["controls"]),
        "delta": m["delta"],
        "delta_ci95": m.get("delta_ci95"),
        "permutation_p": m.get("permutation_p"),
        "holm_p": holm.get(name),
    }


def backtest_export() -> dict[str, Any]:
    primary_path = RESULTS / "backtest" / "primary.json"
    doc = _load(primary_path)
    p = doc["primary"]
    holm = p["holm_adjusted_p"]
    composite = p["signals"]["Any"]
    sensitivity_path = RESULTS / "backtest" / "sensitivity.json"
    sens = _load(sensitivity_path)["sensitivity"]
    s4_path = RESULTS / "backtest" / "posthoc_s4_d026.json"
    s4 = _load(s4_path)
    s5_path = RESULTS / "backtest" / "posthoc_s5_symmetric.json"
    s5 = _load(s5_path)
    return {
        "kind": "public-data aggregates",
        "caveats": [
            SIGNAL_CAVEAT,
            FAERS_CAVEAT,
            "Real manufacturers appear only through public "
            "FDA records linked in the event index; no per-firm score is exported.",
        ],
        "sources": [
            _source(primary_path, doc),
            _source(sensitivity_path, _load(sensitivity_path)),
            _source(s4_path, s4),
            _source(s5_path, s5),
        ],
        "headline": {
            "events": p["events"],
            "controls": p["controls"],
            "composite": _signal_row("Any", composite, holm),
            "decision": p["decision"],
            "minimum_detectable_delta": p["minimum_detectable_delta"],
            "lead_time_data_date": composite["lead_time_data_date"],
            "lead_time_availability_adjusted": composite["lead_time_availability_adjusted"],
            "lead_time_caveat": "Conditional on the events where the composite fired; controls "
            "fire as often, so this is not evidence of general early warning.",
        },
        "signals": [
            _signal_row(s, p["signals"][s], holm) for s in ("S1", "S2", "S3", "S4", "S5", "Any")
        ],
        "informative_signals": p["informative_signals"],
        "sensitivity": [
            {
                "analysis_id": a["analysis_id"],
                "description": a["description"],
                "decision": a["result"].get("decision"),
                "composite_delta": a["result"]["signals"]["Any"]["delta"],
                "composite_delta_ci95": a["result"]["signals"]["Any"].get("delta_ci95"),
                "changed_conclusions": sorted((a.get("comparison") or {}).get("changed", {})),
            }
            for a in sens
        ],
        "posthoc": {
            "label": "Post hoc: written after the results were read; not pre-specified. The "
            "registered results above remain primary.",
            "s4_corrected": {
                name: {
                    "s4": _signal_row("S4", v["signals"]["S4"], v["holm_adjusted_p"]),
                    "composite": _signal_row("Any", v["signals"]["Any"], v["holm_adjusted_p"]),
                    "decision": v["decision"],
                }
                for name, v in s4["results"].items()
            },
            "s5_symmetric": {
                key: {
                    "definition": s5[key]["definition"],
                    "s5": _signal_row("S5", s5[key]["metrics"]["S5"], {}),
                }
                for key in ("s5_oai_only", "s5_letter_eligible_events")
            },
        },
    }


def simulation_export(version: str | None = None) -> dict[str, Any]:
    """Signal Lab data from the newest simulation evaluation (v2 when it exists)."""
    if version is None:
        version = "v2" if (RESULTS / "simulation" / "v2" / "evaluation.json").exists() else "v1"
    path = RESULTS / "simulation" / version / "evaluation.json"
    doc = _load(path)
    nulls = doc["no_defect_summary"]
    scenarios = []
    for label, entry in doc["scenarios"].items():
        if entry["effect_size"] == 1.0:
            continue
        for method, m in entry["methods"].items():
            if not m or "detection" not in m:
                continue
            det = m["detection"]
            scenarios.append(
                {
                    "scenario": label,
                    "effect_size": entry["effect_size"],
                    "population": entry["population"],
                    "churn": entry["churn"],
                    "method": method,
                    "detection_rate": det["rate"],
                    "detection_ci95": det["wilson95"],
                    "replicates": det["n"],
                    "median_weeks_to_detection": m["time_to_detection_weeks"]["median"],
                }
            )
    return {
        "kind": "synthetic demo",
        "plan_version": version,
        "caveats": [SYNTHETIC_CAVEAT, SIGNAL_CAVEAT],
        "sources": [_source(path, doc)],
        "manufacturers": doc["manufacturers"],
        "molecules": doc["molecules"],
        "methods": METHOD_NAMES,
        "no_defect_family_wise": {
            method: {
                "replicates": v["replicates"],
                "with_any_alarm": v["replicates_with_any_alarm"],
                "rate": v["family_wise_rate"],
                "ci95": v["wilson95"],
                "fails_20_percent_rule": v.get("fails_family_wise_rule"),
            }
            for method, v in nulls.items()
        },
        "acceptance": doc["acceptance"],
        "detection": scenarios,
        "switch_classification_by_churn": doc["switch_classification_by_churn"],
    }


def recall_export() -> dict[str, Any]:
    path = RESULTS / "recall" / "demo_response.json"
    doc = _load(path)
    return {
        "kind": "synthetic demo",
        "caveats": [SYNTHETIC_CAVEAT, "Not medical advice. Every outreach draft needs human "
                    "approval; nothing is sent."],
        "sources": [_source(path, doc)],
        **{k: doc[k] for k in ("recall", "data", "affected_members", "affected_pharmacies",
                               "alternatives", "time_to_list_seconds")},
        "outreach": {k: doc["outreach_queue"][k] for k in ("items", "status", "by_language",
                                                         "english_readability",
                                                         "translation_review")},
    }  # fmt: skip


CDS_SERVICE_URL = "https://switchback-cds-hooks.vercel.app"  # ADR 0007


def pharmacists_export() -> dict[str, Any]:
    """CDS Hooks discovery, example cards from the service code, and the public sandbox check."""
    from switchback.cdshooks import service

    catalog, recalls, signals = service.demo_inputs()
    recalled = recalls[0].ndcs[0]
    examples = [
        (
            "Order for the recalled synthetic NDC",
            "NDC",
            recalled,
            service.cards_for([recalled], recalls, signals, catalog),
        ),
        (
            "Order for a synthetic NDC with an open review signal",
            "NDC",
            signals[0].ndc,
            service.cards_for([signals[0].ndc], recalls, signals, catalog),
        ),
        (
            "Order coded with RxNorm (as the public sandbox sends it)",
            "RxNorm",
            "861007",
            service.molecule_cards(["861007"], recalls, catalog),
        ),
    ]
    sandbox_path = RESULTS / "deploy" / "cds_sandbox_check.json"
    sandbox = _load(sandbox_path)
    makers = sorted({p.manufacturer for p in catalog})
    return {
        "kind": "synthetic demo",
        "caveats": [SYNTHETIC_CAVEAT, SIGNAL_CAVEAT, "Not medical advice. Any change is the "
                    "pharmacist's and prescriber's decision."],
        "sources": [_source(sandbox_path, sandbox)],
        "manufacturers": makers,
        "service": {
            "base_url": CDS_SERVICE_URL,
            "discovery_url": f"{CDS_SERVICE_URL}/cds-services",
            "service_url": f"{CDS_SERVICE_URL}/cds-services/{service.SERVICE_ID}",
            "hook": "order-select",
        },
        "discovery": service.discovery(),
        "examples": [
            {"label": label, "code_system": system, "code": code,
             "cards": [{k: v for k, v in card.items() if k != "uuid"} for card in cards]}
            for label, system, code, cards in examples
        ],
        "sandbox_check": {
            "pass": sandbox["pass"],
            "generated_at_utc": sandbox["provenance"]["generated_at_utc"],
            "checks": [
                {k: c[k] for k in ("order", "hook", "coding", "cards", "expected_cards", "pass")}
                for c in sandbox["checks"]
            ],
        },
    }  # fmt: skip


def check_export(name: str, payload: dict[str, Any]) -> None:
    """Refuse exports without caveats, or synthetic exports naming a non-fictional maker."""
    if not payload.get("caveats"):
        raise ValueError(f"{name}: no caveats")
    if payload.get("kind") == "synthetic demo":
        text = json.dumps(payload)
        makers = set(payload.get("manufacturers", [])) | {
            p["manufacturer"] for p in payload.get("alternatives", [])
        }
        unknown = makers - set(MANUFACTURERS)
        if unknown:
            raise ValueError(f"{name}: non-fictional manufacturer(s) {sorted(unknown)}")
        if "synthetic" not in text.lower():
            raise ValueError(f"{name}: synthetic export without a synthetic label")


def export_all(out_dir: Path = OUT_DIR) -> list[str]:
    payloads = {
        "backtest.json": backtest_export(),
        "signal_lab.json": simulation_export(),
        "recall_demo.json": recall_export(),
        "pharmacists.json": pharmacists_export(),
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for name, payload in payloads.items():
        check_export(name, payload)
        path = out_dir / name
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
        written.append(str(path.relative_to(REPO_ROOT)))
    return written
