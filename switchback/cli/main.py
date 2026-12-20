"""The ``switchback`` command-line interface."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Annotated

import typer

from switchback import __version__
from switchback.config import REQUIRED_KEY_NAMES, key_presence, keys_file_path, load_settings
from switchback.feasibility import BIGQUERY_SPIKES, KEY_SPIKES, Spike, SpikeResult, run_spikes
from switchback.provenance import REPO_ROOT, current_provenance, write_results

app = typer.Typer(help="Switchback: real-world quality signals for generic drugs.")

FEASIBILITY_RESULTS = REPO_ROOT / "results" / "feasibility.json"


@app.command()
def version() -> None:
    """Print the package version."""
    typer.echo(__version__)


@app.command()
def doctor() -> None:
    """Check local prerequisites. Prints key NAMES and whether each is set, never values."""
    path = keys_file_path()
    typer.echo(f"keys file: {path} ({'found' if path.is_file() else 'MISSING'})")
    for name, present in key_presence().items():
        required = "required" if name in REQUIRED_KEY_NAMES else "optional"
        typer.echo(f"  {name:<16} {'set' if present else 'not set'} ({required})")
    for tool in ("gcloud", "bq", "npx", "java", "docker"):
        typer.echo(f"tool {tool:<7} {'ok' if shutil.which(tool) else 'MISSING'}")


def _print_results(results: list[SpikeResult]) -> None:
    for result in results:
        mark = "PASS" if result.passed else "FAIL"
        typer.echo(f"[{mark}] {result.name}: {result.detail}")


@app.command()
def feasibility(
    only: Annotated[str, typer.Option(help="Which spikes to run: all, keys, or bigquery.")] = "all",
    output: Annotated[Path, typer.Option(help="Results JSON path.")] = FEASIBILITY_RESULTS,
) -> None:
    """Run the Phase 0 feasibility spikes and write a results file with provenance."""
    settings = load_settings()
    spikes: tuple[Spike, ...] = ()
    if only in {"all", "keys"}:
        spikes += KEY_SPIKES
    if only in {"all", "bigquery"}:
        if settings.gcp_project_id is None:
            typer.echo("GCP_PROJECT_ID is not set in the keys file.", err=True)
            raise typer.Exit(code=2)
        spikes += BIGQUERY_SPIKES
    results = run_spikes(settings, spikes)
    _print_results(results)
    write_results(
        output,
        {
            "gcp_project_id": settings.gcp_project_id,
            "bq_location": settings.bq_location,
            "spikes": [result.model_dump() for result in results],
        },
        current_provenance(),
    )
    typer.echo(f"wrote {output.relative_to(REPO_ROOT) if output.is_absolute() else output}")
    if not all(result.passed for result in results):
        raise typer.Exit(code=1)


@app.command()
def ingest(
    source: Annotated[
        list[str] | None, typer.Option(help="Source name(s) to run; default: all, in order.")
    ] = None,
    load: Annotated[bool, typer.Option(help="Batch-load staged tables into BigQuery.")] = True,
) -> None:
    """Download, validate, stage and load every data source (Phase 2)."""
    from switchback.ingest.common import IngestContext
    from switchback.ingest.http import PoliteClient
    from switchback.ingest.registry import SOURCES

    names = source or list(SOURCES)
    unknown = [name for name in names if name not in SOURCES]
    if unknown:
        typer.echo(
            f"unknown source(s): {', '.join(unknown)}; known: {', '.join(SOURCES)}", err=True
        )
        raise typer.Exit(code=2)
    settings = load_settings()
    client = PoliteClient()
    ctx = IngestContext(settings=settings, http=client, load=load, log=typer.echo)
    from switchback.ingest.sources.manual import ManualFilesMissingError

    waiting: list[str] = []
    try:
        for name in names:
            typer.echo(f"[{name}]")
            try:
                SOURCES[name](ctx)
            except ManualFilesMissingError as exc:
                typer.echo(f"  WAITING FOR MANUAL FILES: {exc}", err=True)
                waiting.append(name)
    finally:
        client.close()
    if waiting:
        typer.echo(f"manual sources not yet ingested: {', '.join(waiting)}", err=True)
        raise typer.Exit(code=3)


@app.command("resolve-firms")
def resolve_firms(
    load: Annotated[
        bool, typer.Option(help="Batch-load the identity tables into BigQuery.")
    ] = True,
) -> None:
    """Phase 3: resolve firm mentions across sources, evaluate, write results, load tables."""
    from switchback.identity.pipeline import run
    from switchback.ingest.common import IngestContext
    from switchback.ingest.http import PoliteClient

    client = PoliteClient()
    ctx = IngestContext(settings=load_settings(), http=client, load=load, log=typer.echo)
    try:
        summary = run(ctx)
    finally:
        client.close()
    test = summary["evaluation"]["test"]["all"]["same_characters"]
    typer.echo(
        f"firms {summary['firms']} from {summary['mentions']} mentions; fuzzy threshold "
        f"{summary['fuzzy_threshold']}; test B-cubed precision {test['bcubed_precision']:.3f}, "
        f"recall {test['bcubed_recall']:.3f}"
    )


@app.command("measure-name-variants")
def measure_name_variants(
    load: Annotated[bool, typer.Option(help="Batch-load the impact table into BigQuery.")] = True,
) -> None:
    """R-016.2: firm-level vs per-name FAERS unique counts (run after resolve-firms)."""
    from switchback.identity.variants import run_measurement
    from switchback.ingest.common import IngestContext
    from switchback.ingest.http import PoliteClient

    client = PoliteClient()
    ctx = IngestContext(settings=load_settings(), http=client, load=load, log=typer.echo)
    try:
        summary = run_measurement(ctx)
    finally:
        client.close()
    typer.echo(
        f"pairs {summary['pairs']}; changed {summary['pairs_changed']} "
        f"({summary['pairs_changed_10pct_and_5_reports']} by >=10% and >=5 reports); "
        f"too long {summary['pairs_query_too_long']}"
    )


@app.command("faers-firm-series")
def faers_firm_series(
    load: Annotated[bool, typer.Option(help="Batch-load raw_openfda.faers_firm_*.")] = True,
) -> None:
    """D-015: firm-level unique-attribution FAERS daily series (run after resolve-firms)."""
    from switchback.identity.faers_firm_series import run
    from switchback.ingest.common import IngestContext
    from switchback.ingest.http import PoliteClient

    client = PoliteClient()
    ctx = IngestContext(settings=load_settings(), http=client, load=load, log=typer.echo)
    try:
        record = run(ctx)
    finally:
        client.close()
    typer.echo(f"done: {[(t.name, t.rows_valid) for t in record.tables]}")


@app.command("extract-letters")
def extract_letters(
    set_name: Annotated[str, typer.Option("--set", help="dev or test")] = "dev",
    prompt: Annotated[
        str, typer.Option(help="Prompt version (prompts/warning_letter_<v>.md)")
    ] = "v1",
    limit: Annotated[int | None, typer.Option(help="At most this many new letters")] = None,
) -> None:
    """Phase 4: extract warning letters with the pinned local model (resumable)."""
    import os
    import subprocess

    from switchback.extract.run import ollama_client, run_set

    client = ollama_client(typer.echo)
    # Keep the Mac from idle-sleeping while this process runs (owner R-024.A4).
    caffeinate = subprocess.Popen(  # noqa: S603 - fixed command, own pid
        ["caffeinate", "-i", "-w", str(os.getpid())]  # noqa: S607
    )
    try:
        progress = run_set(client, set_name, prompt, limit, typer.echo)
    finally:
        client.close()
        caffeinate.terminate()
    typer.echo(f"{progress['letters_done']}/{progress['letters_in_set']} done "
               f"(ok {progress['ok']}, rejected {progress['rejected']}); "
               f"stop: {progress['last_stop_reason']}")  # fmt: skip


@app.command("freeze-prompt")
def freeze_prompt_command(
    prompt: Annotated[str, typer.Option(help="Prompt version to freeze")],
) -> None:
    """Phase 4: record the prompt hash; commit before any test-set letter is run."""
    from switchback.extract.run import freeze_prompt

    record = freeze_prompt(prompt)
    typer.echo(f"frozen {record['prompt_file']} sha256 {record['prompt_sha256']}")


@app.command("evaluate-letters")
def evaluate_letters(
    set_name: Annotated[str, typer.Option("--set", help="dev or test")] = "dev",
    prompt: Annotated[str, typer.Option(help="Prompt version")] = "v1",
    exploratory_gemini: Annotated[
        bool, typer.Option(help="Score the 22 Gemini dev letters (exploratory comparison only).")
    ] = False,
) -> None:
    """Phase 4: score extractions against the 21 CFR ground truth; write a results file."""
    from switchback.extract.evaluate import evaluate_set
    from switchback.extract.run import EXPLORATORY_MODEL, MODEL

    model = EXPLORATORY_MODEL if exploratory_gemini else MODEL
    result = evaluate_set(set_name, prompt, model, audit=not exploratory_gemini)
    if exploratory_gemini:
        result["label"] = "EXPLORATORY comparison only (R-027.1c); not part of the main evaluation"
        name = f"warning_letter_exploratory_gemini_{set_name}_{prompt}.json"
    elif set_name == "test":
        name = "warning_letter_extraction_eval.json"
    else:
        name = f"warning_letter_dev_eval_{prompt}.json"
    write_results(REPO_ROOT / "results" / name, result, current_provenance())
    micro, acc = result["micro"], result["accepted_only"]["micro"]
    altered = result["quote_verification"]["rejected_for_altered_quotes"]
    typer.echo(f"{set_name} {prompt}: letters {result['letters_evaluated']}; end-to-end micro P "
               f"{micro['precision']['value']}, R {micro['recall']['value']}; accepted-only "
               f"micro P {acc['precision']['value']}, R {acc['recall']['value']}; rejected for "
               f"altered quotes {altered['value']} (95% CI {altered['ci95']}); ambiguity "
               f"{result['ambiguity_disagreements']['count']}")  # fmt: skip


@app.command("load-extractions")
def load_extractions(
    load: Annotated[bool, typer.Option(help="Batch-load raw_fda.letter_* tables.")] = True,
) -> None:
    """Phase 4: load frozen-prompt extractions and CFR ground truth to BigQuery."""
    from switchback.extract.load import load as load_tables
    from switchback.ingest.common import IngestContext
    from switchback.ingest.http import PoliteClient

    client = PoliteClient()
    ctx = IngestContext(settings=load_settings(), http=client, load=load, log=typer.echo)
    try:
        loaded = load_tables(ctx)
    finally:
        client.close()
    typer.echo(f"rows: {loaded}")


@app.command("ndc-history")
def ndc_history(
    load: Annotated[bool, typer.Option(help="Batch-load raw_nlm.ndc_properties.")] = True,
) -> None:
    """R-017.1: RxNav properties of recall NDCs (incl. inactive); validate ANDA agreement."""
    from switchback.identity.ndc_history import run
    from switchback.ingest.common import IngestContext
    from switchback.ingest.http import PoliteClient

    client = PoliteClient()
    ctx = IngestContext(settings=load_settings(), http=client, load=load, log=typer.echo)
    try:
        summary = run(ctx)
    finally:
        client.close()
    check = summary["validation"]
    typer.echo(
        f"queries {summary['queries']}; agreement {check['agreement']} on "
        f"{check['ndcs_in_both_with_known_history']} NDCs; passes {check['passes']}"
    )


@app.command("build-models")
def build_models() -> None:
    """Phase 3: rebuild every Dataform table and assertion from scratch; write results."""
    from switchback.models import build

    try:
        summary = build(load_settings(), typer.echo)
    except RuntimeError as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=1) from error
    actions = summary["actions"]
    typer.echo(
        f"tables {actions['tables_created']}, assertions passed {actions['assertions_passed']}; "
        f"recall events {summary['recall_events_primary']['events']}"
    )


@app.command("faers-bulk-extract")
def faers_bulk_extract() -> None:
    """Stream openFDA's FAERS bulk files and keep compact target-ingredient extracts (D-012).

    Resumable (a marker per partition) and needs no API results, so it can run while the API
    series are still being fetched. ``switchback ingest --source openfda_faers_bulk`` then
    counts, validates and loads.
    """
    from switchback.ingest.common import IngestContext
    from switchback.ingest.http import PoliteClient
    from switchback.ingest.sources import faers_bulk
    from switchback.ingest.sources.rxnorm import _read_staged

    client = PoliteClient()
    ctx = IngestContext(settings=load_settings(), http=client, load=False, log=typer.echo)
    try:
        scope = _read_staged("rxnorm", "scope_ingredients")
        by_rxcui = {row["ingredient_rxcui"]: row for row in scope}
        targets = faers_bulk.target_ingredients(ctx, scope)
        wanted = targets["affected"] + targets["validation_extra"]
        names = [by_rxcui[r]["ingredient_name"] for r in wanted]
        typer.echo(f"affected: {targets['affected']}; validation: {targets['validation_extra']}")
        typer.echo(f"ingredients: {names}")
        substances = sorted({s for r in wanted for s in by_rxcui[r]["substance_names"]})
        makers = sorted({m for r in wanted for m in by_rxcui[r]["manufacturer_names"]})
        export_date, records = faers_bulk.run_extract(ctx, substances, makers)
    finally:
        client.close()
    typer.echo(
        f"export {export_date}: {len(records)} partitions, "
        f"{sum(r['records'] for r in records)} reports, {sum(r['kept'] for r in records)} kept"
    )


@app.command("ingest-report")
def ingest_report(
    output: Annotated[Path, typer.Option(help="Results JSON path.")] = REPO_ROOT
    / "results"
    / "ingest_summary.json",
) -> None:
    """Write row counts, BigQuery storage and measured publication lags (with provenance)."""
    import datetime as dt

    from switchback.ingest import bq
    from switchback.ingest.http import PoliteClient
    from switchback.ingest.manifest import load_manifest
    from switchback.ingest.report import build_summary, sdud_latest_available

    settings = load_settings()
    bq_client = bq.client_for(settings)
    storage = bq.storage_report(bq_client)
    storage["expiries"] = bq.table_expiries(bq_client)
    storage["month_query_bytes"] = bq.month_query_bytes(bq_client)
    client = PoliteClient()
    try:
        live = sdud_latest_available(client, dt.date.today())
    finally:
        client.close()
    summary = build_summary(storage, live)
    manifest = load_manifest()
    write_results(
        output,
        summary,
        current_provenance(
            data_snapshot_date=(manifest.snapshot_started_utc or "")[:10] or None,
            source_versions={
                name: record.source_version or "" for name, record in manifest.sources.items()
            },
        ),
    )
    share = storage["share_of_limit"]
    typer.echo(f"BigQuery raw_* storage: {storage['total_bytes']:,} bytes ({share:.1%} of 10 GiB)")
    typer.echo(f"wrote {output}")


@app.command("ingest-status")
def ingest_status() -> None:
    """Show ingest progress measured from files on disk (manifest and HTTP cache)."""
    from switchback.ingest.status import status

    report = status()
    typer.echo(f"complete: {', '.join(report['complete_sources'])}")
    for name in ("openfda_faers_queries", "warning_letter_texts"):
        item = report[name]
        share = item["cached"] / item["planned"] if item["planned"] else 0.0
        typer.echo(f"{name}: {item['cached']:,}/{item['planned']:,} ({share:.0%})")


@app.command("check-expiry")
def check_expiry(
    warn_days: Annotated[int, typer.Option(help="Warn when a table expires within N days.")] = 14,
) -> None:
    """List raw_* table expiry dates; exit 1 if any table expires within ``warn_days``.

    Sandbox tables expire 60 days after their last load. Rebuild with ``make ingest``
    (see docs/runbook.md) when this warns.
    """
    import datetime as dt

    from switchback.ingest import bq

    client = bq.client_for(load_settings())
    expiries = bq.table_expiries(client)
    for row in expiries:
        typer.echo(f"{row['expires_utc'] or 'never':<34} {row['table']}")
    flagged = bq.expiry_warnings(expiries, dt.datetime.now(dt.UTC), warn_days)
    if flagged:
        for row in flagged:
            typer.echo(f"WARNING: {row['table']} expires in {row['days_left']} days", err=True)
        typer.echo("Rebuild with `make ingest` (docs/runbook.md).", err=True)
        raise typer.Exit(code=1)
    soonest = expiries[0]["expires_utc"] if expiries else None
    typer.echo(f"ok: no table expires within {warn_days} days (soonest {soonest})")


@app.command("refresh-check")
def refresh_check(
    dry_run: Annotated[
        bool, typer.Option(help="List tables and check freshness; change no expiry.")
    ] = False,
    output: Annotated[Path, typer.Option(help="Results file.")] = (
        REPO_ROOT / "results" / "refresh" / "refresh_check.json"
    ),
    summary: Annotated[
        Path | None, typer.Option(help="Also append a Markdown summary here.")
    ] = None,
    warn_days: Annotated[
        int, typer.Option(help="Fail if a kept table expires within N days.")
    ] = 14,
) -> None:
    """Phase 9 scheduled job: keep sandbox tables alive and report upstream freshness (ADR 0008).

    Extends every Switchback table's expiry to 59 days from now (metadata only, no data read),
    then compares openFDA's export dates with this repo's snapshot. Exit 1 if a kept table
    still expires within ``warn_days`` afterwards.
    """
    import datetime as dt

    from switchback import refresh
    from switchback.ingest import bq

    client = bq.client_for(load_settings())
    now = dt.datetime.now(dt.UTC)
    alive = refresh.keep_alive(client, now, dry_run=dry_run)
    soonest = refresh.soonest_expiry(client, alive["tables"])

    index = refresh.fetch_download_index()
    snapshot = refresh.snapshot_export_dates(refresh.load_summary())
    report = {
        "keep_alive": {k: v for k, v in alive.items() if k != "tables"},
        "soonest_expiry_utc": soonest,
        "freshness": refresh.freshness(snapshot, index),
    }
    write_results(output, report, current_provenance(source_versions=snapshot))  # type: ignore[arg-type]
    text = refresh.markdown_report(report)
    typer.echo(text)
    if summary is not None:
        with summary.open("a", encoding="utf-8") as handle:
            handle.write(text)
    if soonest and dt.datetime.fromisoformat(soonest) <= now + dt.timedelta(days=warn_days):
        typer.echo(f"WARNING: a kept table expires on {soonest}", err=True)
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()


@app.command("backtest")
def backtest(
    resamples: Annotated[int, typer.Option(help="Bootstrap and permutation resamples")] = 10_000,
) -> None:
    """Phase 5: run the analysis once on real data (protocol-v1); writes results/backtest/.

    Refuses to run unless HEAD carries the tag ``analysis-v1.1`` and the tree is clean, so the
    analysis code is fixed before any outcome data is computed (R-044.1). ``analysis-v1`` was
    stopped without results (D-024); ``analysis-v1.1`` carries its fix and D-025.
    """
    from switchback.backtest.run import git_tags_at_head, run_backtest

    provenance = current_provenance()
    if "analysis-v1.1" not in git_tags_at_head() or not provenance.git_tree_clean:
        typer.echo("refusing: HEAD must be tagged analysis-v1.1 with a clean tree", err=True)
        raise typer.Exit(code=1)
    payload = run_backtest(load_settings(), typer.echo, n_resamples=resamples)
    typer.echo(f"backtest complete: primary decision {payload['primary'].get('decision')}")


@app.command("simulate")
def simulate_command(
    step: Annotated[
        str, typer.Argument(help="names | cohort | timing | grid (run in this order)")
    ] = "grid",
    workers: Annotated[int, typer.Option(help="Worker processes for the grid")] = 4,
) -> None:
    """Phase 6: synthetic population, simulator and Monte Carlo grid (docs/simulation-plan.md;
    set SWITCHBACK_SIM_PLAN=2 for docs/simulation-plan-v2.md).

    Synthetic data and fictional manufacturers only. Every step refuses to run unless the plan
    file matches its frozen hash and the working tree is clean, so results are traceable.
    """
    from switchback.simulate import config as sim_config
    from switchback.simulate import runner
    from switchback.simulate.names import check_names
    from switchback.simulate.population import members_per_molecule, select_molecules

    sim_config.check_plan_frozen()
    provenance = current_provenance(seeds={"master": sim_config.MASTER_SEED})
    if not provenance.git_tree_clean:
        typer.echo("refusing: the working tree must be clean", err=True)
        raise typer.Exit(code=1)
    out_dir = REPO_ROOT / "results" / "simulation" / sim_config.RESULTS_SUBDIR
    if step == "names":
        result = check_names()
        write_results(out_dir / "name_check.json", result, provenance)
        typer.echo(f"name check: all pass = {result['all_pass']}")
        if not result["all_pass"]:
            raise typer.Exit(code=1)
    elif step == "cohort":
        episodes, export_end, molecules = runner.base_population()
        counts = members_per_molecule(episodes)
        payload = {
            "synthea_version_file": "sim/synthea/VERSION",
            "export_end": export_end.isoformat(),
            "members_per_molecule": dict(sorted(counts.items())),
            "selection_by_condition": select_molecules(counts),
            "molecules_used": list(molecules),
            "cells": len(molecules) * len(sim_config.MANUFACTURERS),
            "manufacturers": list(sim_config.MANUFACTURERS),
            "rule": "first molecule of each row with >= 100 members (plan 2); D-027",
        }
        write_results(out_dir / "cohort.json", payload, provenance)
        typer.echo(f"cohort: molecules {list(molecules)}")
    elif step == "timing":
        timing = runner.timing_check(typer.echo)
        write_results(out_dir / "timing.json", timing, provenance)
    elif step == "grid":
        runner.run_grid(workers=workers, log=typer.echo)
        typer.echo("simulation grid complete")
    else:
        typer.echo(f"unknown step {step!r}", err=True)
        raise typer.Exit(code=2)


@app.command("recall")
def recall_command(
    step: Annotated[str, typer.Argument(help="catalog | demo-data | demo | llm-drafts")] = "demo",
) -> None:
    """Phase 7: recall response on synthetic data (fictional manufacturers, synthetic members).

    ``catalog`` checks the synthetic NDC labeler codes against real ones and reads TE codes from
    the Orange Book; ``demo-data`` builds synthetic dispensing records with the simulator;
    ``demo`` runs a synthetic recall and writes the outreach queue (every item pending human
    approval). Results files need a clean tree.
    """
    from switchback.recall import build

    out_dir = REPO_ROOT / "results" / "recall"
    if step == "demo-data":
        data = build.build_demo_data()
        typer.echo(f"demo data: {len(data.members)} members, {len(data.fills)} fills")
        return
    provenance = current_provenance(seeds={"demo": build.DEMO_SEED})
    if not provenance.git_tree_clean:
        typer.echo("refusing: the working tree must be clean", err=True)
        raise typer.Exit(code=1)
    if step == "catalog":
        result = build.build_catalog()
        write_results(out_dir / "catalog_check.json", result, provenance)
        typer.echo(f"catalog: {result['products']} products; labelers absent: "
                   f"{result['labeler_check']['all_absent']}")  # fmt: skip
    elif step == "llm-drafts":
        from switchback.extract.llm import OllamaClient
        from switchback.extract.run import OLLAMA_DIGEST, OLLAMA_NAME
        from switchback.recall.catalog import load_catalog
        from switchback.recall.llm_drafts import model_draft

        catalog = load_catalog()
        client = OllamaClient(OLLAMA_NAME, OLLAMA_DIGEST, log=typer.echo)
        try:
            drafts = [model_draft(client, product, catalog) for product in catalog]
        finally:
            client.close()
        accepted = sum(d["accepted"] for d in drafts)
        payload = {
            "model": f"{OLLAMA_NAME}@{OLLAMA_DIGEST[:12]}",
            "caveat": "Synthetic demo; every draft needs human approval; nothing is sent.",
            "drafts": drafts,
            "accepted": accepted,
            "rejected": len(drafts) - accepted,
        }
        write_results(out_dir / "llm_drafts.json", payload, provenance)
        typer.echo(f"model drafts: {accepted}/{len(drafts)} passed the guardrails")
    elif step == "demo":
        result = build.run_demo()
        write_results(out_dir / "demo_response.json", result, provenance)
        typer.echo(f"demo recall: {result['affected_members']} members, "
                   f"{result['affected_pharmacies']} pharmacies, "
                   f"{result['time_to_list_seconds']:.4f} s to list")  # fmt: skip
    else:
        typer.echo(f"unknown step {step!r}", err=True)
        raise typer.Exit(code=2)


@app.command("fhir-export")
def fhir_export_command(
    fills: Annotated[int, typer.Option(help="Number of synthetic fills in the bundle")] = 20,
) -> None:
    """Phase 7: write a small synthetic FHIR R4 bundle (Patient, Organization,
    MedicationDispense with NDC coding) from the recall demo data, after a structure check."""
    import json

    from switchback.fhir.bundle import build_bundle, validate_bundle
    from switchback.recall.build import DEMO_DATA
    from switchback.recall.catalog import load_catalog
    from switchback.recall.synthetic import DispensingData

    bundle = build_bundle(DispensingData.load(DEMO_DATA), load_catalog(), max_fills=fills)
    problems = validate_bundle(bundle)
    if problems:
        typer.echo(f"bundle fails the structure check: {problems[:5]}", err=True)
        raise typer.Exit(code=1)
    out = REPO_ROOT / "sim" / "fhir" / "synthetic_bundle.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(bundle, indent=2, ensure_ascii=False) + "\n")
    typer.echo(f"wrote {out.relative_to(REPO_ROOT)}: {len(bundle['entry'])} resources")


@app.command("export-site")
def export_site_command() -> None:
    """Phase 8: write site/public/data/*.json from the results files (aggregates and synthetic
    demo data only)."""
    from switchback.exports.site_data import export_all

    for path in export_all():
        typer.echo(f"wrote {path}")


@app.command("evaluate")
def evaluate_command() -> None:
    """Phase 6: metrics, failure regions and power curves from a COMPLETE simulation grid."""
    from switchback.simulate.evaluate import evaluate

    if not current_provenance().git_tree_clean:
        typer.echo("refusing: the working tree must be clean", err=True)
        raise typer.Exit(code=1)
    payload = evaluate()
    typer.echo(f"evaluation written: acceptance {payload.get('acceptance')}")
