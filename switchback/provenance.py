"""Provenance metadata stamped on every results file.

Every number Switchback publishes is generated from a results file, and every results file
records the git commit, whether the working tree was clean, when it was produced, and any
seeds or source snapshot dates supplied by the caller.
"""

from __future__ import annotations

import json
import platform
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

REPO_ROOT = Path(__file__).resolve().parent.parent


def _git(*args: str) -> str | None:
    """Run a read-only git command in the repo; return stdout or ``None`` if git fails."""
    try:
        completed = subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["git", *args],  # noqa: S607 - git resolved from PATH on purpose
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return completed.stdout.strip()


class Provenance(BaseModel):
    """Where and how a result was produced."""

    git_commit: str | None
    git_tree_clean: bool | None
    generated_at_utc: str
    python_version: str
    data_snapshot_date: str | None = None
    source_versions: dict[str, str] = Field(default_factory=dict)
    seeds: dict[str, int] = Field(default_factory=dict)


def current_provenance(
    data_snapshot_date: str | None = None,
    source_versions: dict[str, str] | None = None,
    seeds: dict[str, int] | None = None,
) -> Provenance:
    """Capture provenance for the current process and repo state."""
    status = _git("status", "--porcelain")
    return Provenance(
        git_commit=_git("rev-parse", "HEAD"),
        git_tree_clean=None if status is None else status == "",
        generated_at_utc=datetime.now(UTC).isoformat(timespec="seconds"),
        python_version=platform.python_version(),
        data_snapshot_date=data_snapshot_date,
        source_versions=source_versions or {},
        seeds=seeds or {},
    )


def write_results(path: Path, payload: dict[str, Any], provenance: Provenance) -> None:
    """Write ``payload`` plus provenance as pretty JSON, creating parent folders."""
    path.parent.mkdir(parents=True, exist_ok=True)
    document = {"provenance": provenance.model_dump(), **payload}
    path.write_text(json.dumps(document, indent=2, sort_keys=False) + "\n", encoding="utf-8")
