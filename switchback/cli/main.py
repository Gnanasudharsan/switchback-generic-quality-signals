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


if __name__ == "__main__":
    app()
