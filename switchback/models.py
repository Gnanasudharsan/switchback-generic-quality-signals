"""Phase 3: build the Dataform models from scratch and record what was built.

``switchback build-models`` (``make models``):

1. Writes the git-ignored Dataform credentials file (project and location; ADC auth).
2. Runs every action tagged ``models`` with ``--full-refresh``. Every action is a table or an
   assertion (``CREATE OR REPLACE``; sandbox-safe), so each run rebuilds everything.
3. Fails if any table or assertion failed. The full Dataform log goes to
   ``data/logs/models_build.log`` with key values and the project id redacted.
4. Writes ``results/models_build.json``: actions run, row counts per table, the recall
   eligibility counts per protocol step, and identity coverage numbers.
"""

from __future__ import annotations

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
MIN_TABLES = 31  # staging 17 + intermediate 5 + marts 9: a shorter run is incomplete
ANSI = re.compile(r"\x1b\[[0-9;]*m")

# Descriptive counts recorded with every build (case selection and coverage, no outcomes).
SUMMARY_QUERIES: dict[str, str] = {
    "recall_flowchart": """
        SELECT
          COUNT(DISTINCT recall_number) AS step1_records_in_index_period,
          COUNT(DISTINCT IF(step2_generic, recall_number, NULL)) AS step2_generic,
          COUNT(DISTINCT IF(step2_generic AND step3_oral_solid, recall_number, NULL))
            AS step3_oral_solid,
          COUNT(DISTINCT IF(step2_generic AND step3_oral_solid AND step4_single_ingredient,
                            recall_number, NULL)) AS step4_single_ingredient,
          COUNT(DISTINCT IF(step2_generic AND step3_oral_solid AND step4_single_ingredient
                            AND step5_quality_reason, recall_number, NULL)) AS step5_quality_reason,
          COUNT(DISTINCT IF(eligible, recall_number, NULL)) AS step6_multisource,
          COUNT(DISTINCT IF(n_cited_ndcs = 0, recall_number, NULL)) AS records_citing_no_ndc,
          COUNT(DISTINCT IF(NOT step4_single_ingredient AND any_rxnorm_only_unit,
                            recall_number, NULL)) AS records_with_rxnorm_only_family
        FROM sb_intermediate.int_recall_units""",
    "recall_events": """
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


def dataform_command(settings: Settings) -> list[str]:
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


def build(settings: Settings, log: Callable[[str], None]) -> dict[str, Any]:
    """Run Dataform, summarize, write ``results/models_build.json``; raise if anything failed."""
    from google.cloud import bigquery

    command = dataform_command(settings)
    log("  running Dataform (tables + assertions, tag 'models', full refresh)")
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

    client: Any = bigquery.Client(project=settings.gcp_project_id, location=settings.bq_location)
    try:
        summary: dict[str, Any] = {
            "method": "Phase 3 Dataform models (dataform/, switchback/models.py)",
            "dataform_cli": DATAFORM_CLI,
            "actions": actions,
            "table_rows": table_rows(client),
        }
        for name, sql in SUMMARY_QUERIES.items():
            result = [dict(row) for row in client.query(sql).result()]
            summary[name] = result[0] if len(result) == 1 and name != "product_roles" else result
    finally:
        client.close()
    write_results(REPO_ROOT / "results" / "models_build.json", summary, current_provenance())
    return summary
