"""Phase 3: build the Dataform models from scratch and record what was built.

``switchback build-models`` (``make models``):

1. Writes the git-ignored Dataform credentials file (project and location; ADC auth).
2. Runs every action tagged ``models`` with ``--full-refresh``. Every action is a table or an
   assertion (``CREATE OR REPLACE``; sandbox-safe), so each run rebuilds everything.
3. Runs the two R-017.1 agreement checks (ANDA from ``switchback ndc-history``; dosage-form
   family here) and, if both reach 98%, rebuilds with the recovered recall set as primary.
   Fails if any table or assertion failed. The full Dataform log goes to
   ``data/logs/models_build.log`` with key values and the project id redacted.
4. Writes ``results/models_build.json``: actions run, row counts per table, the recall
   eligibility counts per protocol step, and identity coverage numbers.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from collections.abc import Callable
from typing import Any

from switchback.config import Settings
from switchback.feasibility import DATAFORM_CLI, write_dataform_credentials
from switchback.provenance import REPO_ROOT, current_provenance, write_results

MODEL_DATASETS = ("sb_staging", "sb_intermediate", "sb_marts")
LOG_PATH = REPO_ROOT / "data" / "logs" / "models_build.log"
MIN_TABLES = 35  # staging 20 + intermediate 5 + marts 10: a shorter run is incomplete
ANSI = re.compile(r"\x1b\[[0-9;]*m")

# Descriptive counts recorded with every build (case selection and coverage, no outcomes).
SUMMARY_QUERIES: dict[str, str] = {
    "recall_flowchart_current": """
        SELECT
          COUNT(DISTINCT recall_number) AS step1_records_in_index_period,
          COUNT(DISTINCT IF(step2_generic, recall_number, NULL)) AS step2_generic,
          COUNT(DISTINCT IF(step2_generic AND step3_oral_solid, recall_number, NULL))
            AS step3_oral_solid,
          COUNT(DISTINCT IF(step2_generic AND step3_oral_solid AND step4_single_ingredient,
                            recall_number, NULL)) AS step4_single_ingredient,
          COUNT(DISTINCT IF(step2_generic AND step3_oral_solid AND step4_single_ingredient
                            AND step5_quality_reason, recall_number, NULL)) AS step5_quality_reason,
          COUNT(DISTINCT IF(eligible_current, recall_number, NULL)) AS step6_multisource,
          COUNT(DISTINCT IF(n_cited_ndcs = 0, recall_number, NULL)) AS records_citing_no_ndc,
          COUNT(DISTINCT IF(NOT step4_single_ingredient AND any_rxnorm_only_unit,
                            recall_number, NULL)) AS records_with_rxnorm_only_family
        FROM sb_intermediate.int_recall_units""",
    "recall_flowchart_recovered": """
        WITH r AS (
          SELECT
            recall_number,
            step2_generic_recovered AS s2,
            step2_generic_recovered AND step3_oral_solid_recovered AS s3,
            step2_generic_recovered AND step3_oral_solid_recovered
              AND step4_single_ingredient AS s4,
            step2_generic_recovered AND step3_oral_solid_recovered AND step4_single_ingredient
              AND step5_quality_reason AS s5,
            eligible_recovered AS s6,
            eligible_recovered AND NOT eligible_current AS added,
            step2_generic_recovered AND NOT step2_generic AS via_history
          FROM sb_intermediate.int_recall_units
        )
        SELECT
          COUNT(DISTINCT recall_number) AS step1_records_in_index_period,
          COUNT(DISTINCT IF(s2, recall_number, NULL)) AS step2_generic,
          COUNT(DISTINCT IF(s3, recall_number, NULL)) AS step3_oral_solid,
          COUNT(DISTINCT IF(s4, recall_number, NULL)) AS step4_single_ingredient,
          COUNT(DISTINCT IF(s5, recall_number, NULL)) AS step5_quality_reason,
          COUNT(DISTINCT IF(s6, recall_number, NULL)) AS step6_multisource,
          COUNT(DISTINCT IF(added, recall_number, NULL)) AS records_added_by_recovery,
          COUNT(DISTINCT IF(via_history, recall_number, NULL)) AS records_generic_only_via_history
        FROM r""",
    "events_by_year": """
        WITH both_sets AS (
          SELECT recall_set, index_year FROM sb_marts.fct_recall_events
          UNION ALL
          SELECT recall_set, index_year FROM sb_marts.fct_recall_events_sensitivity
        )
        SELECT index_year,
               COUNTIF(recall_set = 'current') AS events_current,
               COUNTIF(recall_set = 'recovered') AS events_recovered
        FROM both_sets GROUP BY 1 ORDER BY 1""",
    "recall_events_primary": """
        SELECT
          COUNT(*) AS events,
          COUNTIF(s5_assessable) AS s5_assessable,
          COUNTIF(firm_link = 'unlinked') AS firm_unlinked,
          COUNTIF(firm_link = 'ambiguous') AS firm_ambiguous,
          COUNTIF(n_records > 1) AS events_with_several_records,
          COUNTIF(dose_form_family = 'TABLET_IR') AS tablet_ir,
          COUNTIF(dose_form_family = 'TABLET_MR') AS tablet_mr,
          COUNTIF(dose_form_family = 'CAPSULE_IR') AS capsule_ir,
          COUNTIF(dose_form_family = 'CAPSULE_MR') AS capsule_mr
        FROM sb_marts.fct_recall_events""",
    "product_roles": """
        SELECT labeler_role, COUNT(*) AS products,
               COUNTIF(ingredient_rxcui IS NOT NULL AND application_type = 'ANDA'
                       AND dose_form_family IS NOT NULL) AS scope_anda_oral_solid_products
        FROM sb_marts.dim_product GROUP BY 1 ORDER BY 1""",
    "product_resolution": """
        SELECT
          COUNT(*) AS products,
          COUNTIF(firm_id IS NOT NULL) AS with_firm,
          COUNTIF(ingredient_rxcui IS NOT NULL) AS with_scope_ingredient,
          COUNTIF(application_type = 'ANDA') AS anda,
          COUNTIF(application_type = 'ANDA' AND te_code IS NOT NULL) AS anda_with_te_code,
          COUNTIF(ARRAY_LENGTH(te_codes) > 1) AS several_te_codes,
          COUNTIF(is_application_holder IS NULL) AS application_not_in_orange_book
        FROM sb_marts.dim_product""",
    "sdud_coverage": """
        SELECT
          COUNT(*) AS firm_quarter_rows,
          COUNTIF(firm_id IS NULL) AS rows_labeler_not_in_ndc_directory,
          COUNTIF(any_family_from_rxnorm) AS rows_with_family_from_rxnorm
        FROM sb_marts.fct_sdud_quarterly_share""",
    "regulatory_actions": """
        SELECT action_type, COUNT(*) AS actions, COUNT(DISTINCT firm_id) AS firms
        FROM sb_marts.mart_regulatory_timeline GROUP BY 1 ORDER BY 1""",
    "faers_firm_series_coverage": """
        SELECT variant, source, COUNT(*) AS series
        FROM sb_staging.stg_faers_firm_series GROUP BY 1, 2 ORDER BY 1, 2""",
    "faers_reports_by_attribution": """
        SELECT attribution, variant, SUM(reports) AS reports,
          COUNT(DISTINCT CONCAT(firm_key, '|', ingredient_rxcui)) AS firm_ingredient_pairs
        FROM sb_intermediate.int_faers_daily_by_firm GROUP BY 1, 2 ORDER BY 1, 2""",
    "faers_primary_events_firm_series_too_long": """
        SELECT
          COUNT(DISTINCT e.event_key) AS primary_events,
          COUNT(DISTINCT IF(f.source = 'none', e.event_key, NULL)) AS events_firm_all_too_long,
          COUNT(DISTINCT IF(f.firm_id IS NULL, e.event_key, NULL)) AS events_without_firm_series
        FROM sb_marts.fct_recall_events AS e
        LEFT JOIN sb_staging.stg_faers_firm_series AS f
          ON f.firm_id = e.firm_id AND f.ingredient_rxcui = e.ingredient_rxcui
          AND f.variant = 'all'""",
}


def redact(text: str, settings: Settings) -> str:
    """Replace every key value and the project id in ``text`` (no truncation, unlike scrub)."""
    values = [settings.gcp_project_id]
    for secret in (settings.openfda_api_key, settings.gemini_api_key, settings.hf_token):
        if secret is not None:
            values.append(secret.get_secret_value())
    for value in values:
        if value:
            text = text.replace(value, "[redacted]")
    return text


def dataform_command(settings: Settings, primary_recall_set: str = "current") -> list[str]:
    """The Dataform CLI call that rebuilds every ``models`` action."""
    npx = shutil.which("npx")
    if npx is None:
        raise RuntimeError("npx not found: install Node.js (see README, Setup)")
    credentials = write_dataform_credentials(settings)
    return [
        npx,
        "--yes",
        DATAFORM_CLI,
        "run",
        str(REPO_ROOT / "dataform"),
        f"--default-database={settings.gcp_project_id}",
        f"--default-location={settings.bq_location}",
        f"--credentials={credentials}",
        "--tags=models",
        "--full-refresh",
        f"--vars=primary_recall_set={primary_recall_set}",
    ]


def count_actions(log_text: str) -> dict[str, int]:
    """Tables built and assertions passed or failed, from Dataform's run output."""
    plain = ANSI.sub("", log_text)
    return {
        "tables_created": len(re.findall(r"^Table created:", plain, re.MULTILINE)),
        "tables_failed": len(re.findall(r"^Table failed:", plain, re.MULTILINE)),
        "assertions_passed": len(re.findall(r"^Assertion passed:", plain, re.MULTILINE)),
        "assertions_failed": len(re.findall(r"^Assertion failed:", plain, re.MULTILINE)),
    }


def table_rows(client: Any) -> dict[str, int]:
    """Row count of every model table."""
    rows: dict[str, int] = {}
    for dataset in MODEL_DATASETS:
        for item in client.list_tables(dataset):
            rows[f"{dataset}.{item.table_id}"] = int(client.get_table(item).num_rows or 0)
    return dict(sorted(rows.items()))


REPACKAGER_CHECK_SQL = REPO_ROOT / "infra" / "audit" / "repackager_rule_check.sql"
MAX_REPACKAGER_ERROR = 0.05  # R-017.2: above this, the inferred repackagers become role-unknown


def repackager_check(client: Any) -> dict[str, Any]:
    """R-017.2: error rate of the inferred-repackager rule on products with a known answer."""
    rows = list(client.query(REPACKAGER_CHECK_SQL.read_text(encoding="utf-8")).result())
    counts = {(r["rule_says"], r["known_answer"]): int(r["products"]) for r in rows}
    wrong = counts.get(("inferred_repackager", "original"), 0)
    known = wrong + counts.get(("inferred_repackager", "repackager"), 0)
    rate = wrong / known if known else None
    return {
        "counts": [
            {"rule_says": a, "known_answer": b, "products": n}
            for (a, b), n in sorted(counts.items())
        ],
        "inferred_repackagers_with_known_answer": known,
        "inferred_repackagers_wrong": wrong,
        "error_rate": rate,
        "error_rate_ci95_wilson": wilson(wrong, known),
        "threshold": MAX_REPACKAGER_ERROR,
        "rule_kept": rate is not None and rate <= MAX_REPACKAGER_ERROR,
    }


def wilson(successes: int, n: int, z: float = 1.959964) -> list[float] | None:
    """Wilson score 95% interval for a proportion."""
    if n == 0:
        return None
    p = successes / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / (1 + z * z / n)
    return [max(0.0, centre - half), min(1.0, centre + half)]


AGREEMENT_THRESHOLD = 0.98  # R-017.1: both checks must reach this for "recovered" to be primary
NDC_HISTORY_RESULTS = REPO_ROOT / "results" / "ndc_history_validation.json"

# Family-level agreement (D-017) on 11-digit NDCs that the current directory lists and that have
# an RxNorm dose form. The directory family is NULL when the directory product is not an oral
# tablet or capsule; RxNorm's family comes from docs/rxnorm-dose-form-families.md.
FAMILY_CHECK_SQL = """
    SELECT
      COUNT(*) AS ndcs_in_both,
      COUNTIF(IFNULL(family_ndc, 'NONE') = IFNULL(family_rxnorm, 'NONE')) AS agreeing,
      COUNTIF(family_ndc IS NOT NULL AND family_rxnorm IS NOT NULL AND family_ndc != family_rxnorm)
        AS both_oral_solid_different_family,
      COUNTIF(family_ndc IS NULL AND family_rxnorm IS NOT NULL) AS rxnorm_only_oral_solid,
      COUNTIF(family_ndc IS NOT NULL AND family_rxnorm IS NULL) AS directory_only_oral_solid,
      ARRAY_AGG(STRUCT(ndc11, family_ndc, family_rxnorm, rxnorm_dose_form)
                ORDER BY ndc11 LIMIT 20) AS examples_all_rows
    FROM sb_intermediate.int_ndc11_products
    WHERE in_ndc_directory AND rxnorm_dose_form IS NOT NULL"""

FAMILY_DISAGREEMENTS_SQL = """
    SELECT d.dosage_form AS directory_dosage_form, n.rxnorm_dose_form,
           n.family_ndc, n.family_rxnorm, COUNT(*) AS ndcs
    FROM sb_intermediate.int_ndc11_products AS n
    JOIN sb_staging.stg_ndc_products AS d
      ON d.product_ndc = n.product_ndc AND d.is_primary_listing
    WHERE n.in_ndc_directory AND n.rxnorm_dose_form IS NOT NULL
      AND IFNULL(n.family_ndc, 'NONE') != IFNULL(n.family_rxnorm, 'NONE')
    GROUP BY 1, 2, 3, 4 ORDER BY ndcs DESC LIMIT 25"""


def family_check(client: Any) -> dict[str, Any]:
    """Family-level agreement between the NDC directory and the RxNorm mapping (D-017)."""
    row = dict(next(iter(client.query(FAMILY_CHECK_SQL).result())))
    row.pop("examples_all_rows", None)
    n, agreeing = int(row["ndcs_in_both"]), int(row["agreeing"])
    rate = agreeing / n if n else None
    disagreements = [dict(r) for r in client.query(FAMILY_DISAGREEMENTS_SQL).result()]
    return {
        **row,
        "agreement": rate,
        "agreement_ci95_wilson": wilson(agreeing, n),
        "threshold": AGREEMENT_THRESHOLD,
        "passes": rate is not None and rate >= AGREEMENT_THRESHOLD,
        "largest_disagreements": disagreements,
    }


def anda_check() -> dict[str, Any]:
    """The ANDA agreement written by ``switchback ndc-history`` (R-017.1)."""
    if not NDC_HISTORY_RESULTS.is_file():
        raise RuntimeError(f"{NDC_HISTORY_RESULTS} missing: run `switchback ndc-history` first")
    validation: dict[str, Any] = json.loads(NDC_HISTORY_RESULTS.read_text("utf-8"))["validation"]
    return validation


def choose_primary(anda_passes: bool, family_passes: bool) -> str:
    """R-017.1 rule: "recovered" is primary only if BOTH agreement checks pass."""
    return "recovered" if anda_passes and family_passes else "current"


def run_dataform(
    settings: Settings, primary_recall_set: str, log: Callable[[str], None]
) -> dict[str, int]:
    """One full Dataform run; raise if it is incomplete or anything failed."""
    command = dataform_command(settings, primary_recall_set)
    log(f"  running Dataform (tag 'models', full refresh, primary_recall_set={primary_recall_set})")
    # Output goes straight to the log file (no pipe); stdin is closed so nothing can prompt.
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LOG_PATH.open("w", encoding="utf-8") as raw_log:
        completed = subprocess.run(  # noqa: S603 - fixed argv built above
            command,
            stdin=subprocess.DEVNULL,
            stdout=raw_log,
            stderr=subprocess.STDOUT,
            cwd=REPO_ROOT / "dataform",
            check=False,
            timeout=3600,
        )
    output = redact(LOG_PATH.read_text(encoding="utf-8"), settings)
    LOG_PATH.write_text(output, encoding="utf-8")
    actions = count_actions(output)
    if actions["tables_created"] < MIN_TABLES:
        built = actions["tables_created"]
        raise RuntimeError(f"Dataform built only {built} tables; see {LOG_PATH}")
    log(f"  dataform exit {completed.returncode}: {actions}")
    if completed.returncode != 0 or actions["tables_failed"] or actions["assertions_failed"]:
        raise RuntimeError(f"Dataform run failed ({actions}); see {LOG_PATH}")
    return actions


def build(settings: Settings, log: Callable[[str], None]) -> dict[str, Any]:
    """Build, run both agreement checks, rebuild with the primary set they allow; write results.

    The first run makes "current" primary. If the ANDA check (``ndc-history``) and the family
    check both reach 98%, a second full run makes "recovered" primary (R-017.1, D-017).
    """
    from google.cloud import bigquery

    anda = anda_check()
    actions = run_dataform(settings, "current", log)
    client: Any = bigquery.Client(project=settings.gcp_project_id, location=settings.bq_location)
    try:
        family = family_check(client)
        primary = choose_primary(bool(anda["passes"]), bool(family["passes"]))
        log(f"  ANDA agreement {anda['agreement']}, family agreement {family['agreement']}: "
            f"primary recall set = {primary}")  # fmt: skip
        if primary != "current":
            actions = run_dataform(settings, primary, log)
        summary: dict[str, Any] = {
            "method": "Phase 3 Dataform models (dataform/, switchback/models.py)",
            "dataform_cli": DATAFORM_CLI,
            "actions": actions,
            "recall_set_decision": {
                "rule": "recovered is primary only if both agreements are >= 0.98 (R-017.1)",
                "anda_agreement": anda["agreement"],
                "anda_ndcs_compared": anda["ndcs_in_both_with_known_history"],
                "anda_passes": anda["passes"],
                "family_agreement": family["agreement"],
                "family_ndcs_compared": family["ndcs_in_both"],
                "family_passes": family["passes"],
                "primary_recall_set": primary,
            },
            "family_check": family,
            "table_rows": table_rows(client),
        }
        for name, sql in SUMMARY_QUERIES.items():
            result = [dict(row) for row in client.query(sql).result()]
            many = name in (
                "product_roles",
                "events_by_year",
                "regulatory_actions",
                "faers_firm_series_coverage",
                "faers_reports_by_attribution",
            )
            summary[name] = result if many or len(result) != 1 else result[0]
        summary["repackager_rule_check"] = repackager_check(client)
    finally:
        client.close()
    write_results(REPO_ROOT / "results" / "models_build.json", summary, current_provenance())
    return summary
