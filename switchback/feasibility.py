"""Phase 0 feasibility spikes.

Each spike answers one yes/no question about the free-tier environment (BigQuery sandbox,
BigQuery ML, Dataform CLI, openFDA, Gemini) and returns a ``SpikeResult``. Details never
contain secret values: HTTP spikes record status codes only, and exceptions are reduced to
their type name plus a scrubbed message.
"""

from __future__ import annotations

import csv
import re
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
from pydantic import BaseModel

from switchback.config import Settings
from switchback.provenance import REPO_ROOT

SPIKE_DATASET = "sb_spike"
PROJECT_ID_PATTERN = re.compile(r"[a-z][a-z0-9-]{4,28}[a-z0-9]")
DATAFORM_CLI = "@dataform/cli@3.1.5"
OPENFDA_PROBE_URL = "https://api.fda.gov/drug/enforcement.json"
GEMINI_MODELS_URL = "https://generativelanguage.googleapis.com/v1beta/models"


class SpikeResult(BaseModel):
    """Outcome of one feasibility check."""

    name: str
    passed: bool
    detail: str
    data: dict[str, Any] = {}


def scrub(message: str, settings: Settings) -> str:
    """Remove any secret value that might appear inside an error message."""
    for secret in (settings.openfda_api_key, settings.gemini_api_key, settings.hf_token):
        if secret is not None and secret.get_secret_value():
            message = message.replace(secret.get_secret_value(), "[redacted]")
    return message[:300]


def _error_detail(error: Exception, settings: Settings) -> str:
    return f"{type(error).__name__}: {scrub(str(error), settings)}"


# --------------------------------------------------------------------------- HTTP keys


def spike_openfda(settings: Settings) -> SpikeResult:
    """Call openFDA once with the key; record only the HTTP status code."""
    if settings.openfda_api_key is None:
        return SpikeResult(name="openfda_key", passed=False, detail="OPENFDA_API_KEY not set")
    params = {"limit": "1", "api_key": settings.openfda_api_key.get_secret_value()}
    try:
        response = httpx.get(OPENFDA_PROBE_URL, params=params, timeout=30)
    except httpx.HTTPError as error:
        return SpikeResult(name="openfda_key", passed=False, detail=type(error).__name__)
    return SpikeResult(
        name="openfda_key",
        passed=response.status_code == 200,
        detail=f"HTTP {response.status_code}",
        data={"status_code": response.status_code},
    )


def spike_gemini(settings: Settings) -> SpikeResult:
    """List Gemini models with the key (header auth); record status code and model count."""
    if settings.gemini_api_key is None:
        return SpikeResult(name="gemini_key", passed=False, detail="GEMINI_API_KEY not set")
    headers = {"x-goog-api-key": settings.gemini_api_key.get_secret_value()}
    try:
        response = httpx.get(GEMINI_MODELS_URL, headers=headers, timeout=30)
    except httpx.HTTPError as error:
        return SpikeResult(name="gemini_key", passed=False, detail=type(error).__name__)
    model_names: list[str] = []
    if response.status_code == 200:
        model_names = [m.get("name", "") for m in response.json().get("models", [])]
    flash = sorted(name for name in model_names if "flash" in name)
    return SpikeResult(
        name="gemini_key",
        passed=response.status_code == 200,
        detail=f"HTTP {response.status_code}; {len(model_names)} models listed",
        data={"status_code": response.status_code, "flash_models": flash[:15]},
    )


# --------------------------------------------------------------------------- BigQuery


def _bq_client(settings: Settings) -> Any:
    from google.cloud import bigquery

    return bigquery.Client(project=settings.gcp_project_id, location=settings.bq_location)


def _table_id(settings: Settings, table: str) -> str:
    """Build a fully qualified table id from validated config (never from user text)."""
    project = settings.gcp_project_id or ""
    if not PROJECT_ID_PATTERN.fullmatch(project):
        raise ValueError("GCP_PROJECT_ID is not a valid Google Cloud project id")
    return f"{settings.gcp_project_id}.{SPIKE_DATASET}.{table}"


def spike_bq_dataset(settings: Settings) -> SpikeResult:
    """Create the spike dataset (idempotent) and report its default table expiration."""
    from google.cloud import bigquery

    client = _bq_client(settings)
    dataset = bigquery.Dataset(f"{settings.gcp_project_id}.{SPIKE_DATASET}")
    dataset.location = settings.bq_location
    client.create_dataset(dataset, exists_ok=True)
    fetched = client.get_dataset(dataset.reference)
    expiration_ms = fetched.default_table_expiration_ms
    days = None if expiration_ms is None else round(expiration_ms / 86_400_000, 2)
    return SpikeResult(
        name="bq_create_dataset",
        passed=True,
        detail=f"dataset {SPIKE_DATASET} ready; default table expiration = {days} days",
        data={"default_table_expiration_days": days, "location": fetched.location},
    )


def spike_bq_load(settings: Settings) -> SpikeResult:
    """Load a 5-row CSV with a batch load job (not streaming)."""
    from google.cloud import bigquery

    client = _bq_client(settings)
    rows = [("2024-01-0" + str(i), i * 10) for i in range(1, 6)]
    with tempfile.TemporaryDirectory() as folder:
        csv_path = Path(folder) / "spike.csv"
        with csv_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["day", "value"])
            writer.writerows(rows)
        job_config = bigquery.LoadJobConfig(
            source_format=bigquery.SourceFormat.CSV,
            skip_leading_rows=1,
            schema=[
                bigquery.SchemaField("day", "DATE"),
                bigquery.SchemaField("value", "INT64"),
            ],
            write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
        )
        with csv_path.open("rb") as handle:
            job = client.load_table_from_file(
                handle, _table_id(settings, "loaded_csv"), job_config=job_config
            )
        job.result()
    table = client.get_table(_table_id(settings, "loaded_csv"))
    expires = None if table.expires is None else table.expires.isoformat()
    return SpikeResult(
        name="bq_batch_load",
        passed=table.num_rows == len(rows),
        detail=f"load job loaded {table.num_rows} rows; table expires {expires}",
        data={"rows": table.num_rows, "table_expires": expires},
    )


def spike_bq_create_or_replace(settings: Settings) -> SpikeResult:
    """Run CREATE OR REPLACE TABLE ... AS SELECT (the only write pattern we will use)."""
    client = _bq_client(settings)
    sql = (
        f"CREATE OR REPLACE TABLE `{_table_id(settings, 'ctas')}` AS "
        f"SELECT day, value * 2 AS doubled FROM `{_table_id(settings, 'loaded_csv')}`"
    )
    job = client.query(sql)
    job.result()
    table = client.get_table(_table_id(settings, "ctas"))
    return SpikeResult(
        name="bq_create_or_replace",
        passed=table.num_rows == 5,
        detail=f"CTAS produced {table.num_rows} rows; bytes billed {job.total_bytes_billed}",
        data={"rows": table.num_rows, "total_bytes_billed": job.total_bytes_billed},
    )


def spike_bq_dml_blocked(settings: Settings) -> SpikeResult:
    """Confirm DML is rejected. Passing means the project really is in sandbox mode."""
    from google.api_core import exceptions

    client = _bq_client(settings)
    sql = (
        f"INSERT INTO `{_table_id(settings, 'loaded_csv')}` (day, value) "
        "VALUES (DATE '2024-02-01', 1)"
    )
    try:
        client.query(sql).result()
    except exceptions.GoogleAPICallError as error:
        message = scrub(str(error), settings)
        blocked = "billing" in message.lower() or "dml" in message.lower()
        return SpikeResult(
            name="bq_dml_blocked",
            passed=blocked,
            detail=f"DML rejected: {message[:200]}",
            data={"blocked": blocked},
        )
    return SpikeResult(
        name="bq_dml_blocked",
        passed=False,
        detail="DML SUCCEEDED: project is NOT in sandbox mode (billing is linked). Stop.",
        data={"blocked": False},
    )


def spike_bqml_arima(settings: Settings) -> SpikeResult:
    """Train a tiny ARIMA_PLUS model on a generated series and run ML.DETECT_ANOMALIES."""
    client = _bq_client(settings)
    series = _table_id(settings, "arima_series")
    model = _table_id(settings, "arima_model")
    # 26 weeks of a flat weekly count with one planted spike in week 20.
    client.query(
        f"CREATE OR REPLACE TABLE `{series}` AS "
        "SELECT week, IF(n = 20, 60, 20 + MOD(n, 3)) AS reports "
        "FROM UNNEST(GENERATE_DATE_ARRAY(DATE '2024-01-01', DATE '2024-06-24', "
        "INTERVAL 1 WEEK)) AS week WITH OFFSET AS n"
    ).result()
    client.query(
        f"CREATE OR REPLACE MODEL `{model}` OPTIONS ("
        "model_type = 'ARIMA_PLUS', time_series_timestamp_col = 'week', "
        "time_series_data_col = 'reports', data_frequency = 'WEEKLY') "
        f"AS SELECT week, reports FROM `{series}`"
    ).result()
    anomalies = list(
        client.query(
            "SELECT week, reports FROM ML.DETECT_ANOMALIES("
            f"MODEL `{model}`, STRUCT(0.95 AS anomaly_prob_threshold)) "
            "WHERE is_anomaly ORDER BY week"
        ).result()
    )
    weeks = [row["week"].isoformat() for row in anomalies]
    return SpikeResult(
        name="bqml_arima_plus",
        passed=True,
        detail=f"ARIMA_PLUS trained; DETECT_ANOMALIES flagged {len(weeks)} week(s): {weeks}",
        data={"anomaly_weeks": weeks, "planted_spike_week": "2024-05-20"},
    )


# --------------------------------------------------------------------------- Dataform


def write_dataform_credentials(settings: Settings) -> Path:
    """Write the git-ignored ``dataform/.df-credentials.json`` (project + location; ADC auth)."""
    path = REPO_ROOT / "dataform" / ".df-credentials.json"
    path.write_text(
        f'{{"projectId": "{settings.gcp_project_id}", "location": "{settings.bq_location}"}}\n',
        encoding="utf-8",
    )
    return path


def spike_dataform(settings: Settings) -> SpikeResult:
    """Compile and run the one-table Dataform project against the sandbox."""
    npx = shutil.which("npx")
    if npx is None:
        return SpikeResult(name="dataform_run", passed=False, detail="npx not found")
    credentials = write_dataform_credentials(settings)
    command = [
        npx,
        "--yes",
        DATAFORM_CLI,
        "run",
        str(REPO_ROOT / "dataform"),
        f"--default-database={settings.gcp_project_id}",
        f"--default-location={settings.bq_location}",
        f"--credentials={credentials}",
        "--tags=spike",
    ]
    completed = subprocess.run(  # noqa: S603 - fixed argv built above
        command, capture_output=True, text=True, check=False, timeout=600
    )
    output = scrub((completed.stdout + completed.stderr).strip(), settings)
    return SpikeResult(
        name="dataform_run",
        passed=completed.returncode == 0,
        detail=f"exit {completed.returncode}: {output[-250:]}",
        data={"exit_code": completed.returncode},
    )


Spike = Callable[[Settings], SpikeResult]

BIGQUERY_SPIKES: tuple[Spike, ...] = (
    spike_bq_dataset,
    spike_bq_load,
    spike_bq_dml_blocked,
    spike_bq_create_or_replace,
    spike_bqml_arima,
    spike_dataform,
)
KEY_SPIKES: tuple[Spike, ...] = (spike_openfda, spike_gemini)


def run_spikes(settings: Settings, spikes: tuple[Spike, ...]) -> list[SpikeResult]:
    """Run spikes in order and record every outcome.

    An exception in one spike is recorded and does not stop the rest, except that nothing
    runs after a failed DML check: if DML was not rejected, the project may be billed.
    """
    results: list[SpikeResult] = []
    for spike in spikes:
        if results and results[-1].name == "bq_dml_blocked" and not results[-1].passed:
            # Not proven to be a sandbox: refuse to run anything else that could be billed.
            break
        try:
            results.append(spike(settings))
        except Exception as error:  # every failure is recorded, not raised
            name = spike.__name__.removeprefix("spike_")
            results.append(
                SpikeResult(name=name, passed=False, detail=_error_detail(error, settings))
            )
    return results
