"""``data/MANIFEST.json``: what was ingested, from where, when, and with which checksums.

The manifest is the snapshot record the protocol refers to (Section 2): each source entry holds
its retrieval time, the source's own version or export date where one is published, every raw
file's SHA-256 and size, and the row counts that passed and failed validation. It is committed
to git; the data files themselves are not.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel, Field

from switchback.ingest.paths import DATA_DIR, MANIFEST_PATH


class FileRecord(BaseModel):
    """One raw file (or the raw stream behind a filtered extract)."""

    path: str  # relative to data/
    sha256: str
    bytes: int
    source_url: str | None = None
    note: str | None = None


class TableRecord(BaseModel):
    """One validated table and where it was loaded."""

    name: str
    rows_valid: int
    rows_rejected: int
    staged_path: str  # relative to data/
    bigquery_table: str | None = None


class SourceRecord(BaseModel):
    """Manifest entry for one source."""

    source: str
    retrieved_at_utc: str
    source_version: str | None = None
    access: str = "automated"  # automated | manual
    files: list[FileRecord] = Field(default_factory=list)
    tables: list[TableRecord] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    complete: bool = False


class Manifest(BaseModel):
    """The whole manifest file."""

    snapshot_started_utc: str | None = None
    sources: dict[str, SourceRecord] = Field(default_factory=dict)


def sha256_file(path: Path) -> tuple[str, int]:
    """SHA-256 hex digest and size of a file, read in 1 MiB chunks."""
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest(), size


def relative_to_data(path: Path) -> str:
    """Path relative to ``data/`` (POSIX style), for portable manifest entries."""
    return path.resolve().relative_to(DATA_DIR.resolve()).as_posix()


def file_record(path: Path, source_url: str | None = None, note: str | None = None) -> FileRecord:
    """Hash a file and describe it for the manifest."""
    digest, size = sha256_file(path)
    return FileRecord(
        path=relative_to_data(path), sha256=digest, bytes=size, source_url=source_url, note=note
    )


def load_manifest(path: Path = MANIFEST_PATH) -> Manifest:
    """Read the manifest, or return an empty one."""
    if not path.is_file():
        return Manifest()
    return Manifest.model_validate_json(path.read_text(encoding="utf-8"))


def save_source(record: SourceRecord, path: Path = MANIFEST_PATH) -> None:
    """Replace one source's entry and rewrite the manifest (sorted, stable formatting).

    An exclusive lock on a sidecar file makes this safe when two ingest runs (for example the
    slow warning-letter fetch and the FAERS queries) finish at the same time.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with (path.parent / ".manifest.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        manifest = load_manifest(path)
        if manifest.snapshot_started_utc is None:
            manifest.snapshot_started_utc = record.retrieved_at_utc
        manifest.sources[record.source] = record
        manifest.sources = dict(sorted(manifest.sources.items()))
        path.write_text(json.dumps(manifest.model_dump(), indent=2) + "\n", encoding="utf-8")


def now_utc() -> str:
    """Current UTC time, ISO 8601, second precision."""
    return datetime.now(UTC).isoformat(timespec="seconds")
