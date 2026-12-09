"""Local data layout. Everything under ``data/`` except ``MANIFEST.json`` is gitignored.

```
data/
  MANIFEST.json      checksums, row counts and versions of every ingested file (committed)
  raw/<source>/      files exactly as downloaded (or the filtered extract, for SDUD)
  manual/<source>/   files the owner saved by hand from a browser (sites that block scripts)
  cache/http/        HTTP response cache, keyed by request (API keys never part of the key)
  staged/<source>/   validated Parquet files that are batch-loaded into BigQuery
  rejected/          one JSONL log per source of rows that failed validation
```
"""

from __future__ import annotations

from pathlib import Path

from switchback.provenance import REPO_ROOT

DATA_DIR = REPO_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
MANUAL_DIR = DATA_DIR / "manual"
CACHE_DIR = DATA_DIR / "cache" / "http"
STAGED_DIR = DATA_DIR / "staged"
REJECTED_DIR = DATA_DIR / "rejected"
MANIFEST_PATH = DATA_DIR / "MANIFEST.json"


def raw_dir(source: str) -> Path:
    """Directory for one source's raw files (created on demand)."""
    path = RAW_DIR / source
    path.mkdir(parents=True, exist_ok=True)
    return path


def staged_dir(source: str) -> Path:
    """Directory for one source's validated Parquet files (created on demand)."""
    path = STAGED_DIR / source
    path.mkdir(parents=True, exist_ok=True)
    return path


def manual_dir(source: str) -> Path:
    """Directory where the owner drops hand-downloaded files for one source."""
    path = MANUAL_DIR / source
    path.mkdir(parents=True, exist_ok=True)
    return path
