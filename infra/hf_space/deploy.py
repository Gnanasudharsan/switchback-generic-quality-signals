"""Stage and (optionally) upload the CDS Hooks demo as a Hugging Face Docker Space (Phase 8).

The Space holds only what the CDS Hooks service imports: a handful of ``switchback`` modules and
the synthetic catalog (``sim/catalog/products.json``). No real data, no secrets. The Space runs
``uvicorn switchback.cdshooks.service:app`` on port 7860.

Usage::

    uv run python infra/hf_space/deploy.py --stage-only   # build and check infra/hf_space/build/
    uv run python infra/hf_space/deploy.py --space <user>/<name>

The token is read from ``~/.switchback/keys.env`` (``HF_TOKEN``) inside the process and is never
printed. The staged folder is smoke-tested in a subprocess before any upload.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from switchback.provenance import REPO_ROOT

HERE = REPO_ROOT / "infra" / "hf_space"
BUILD = HERE / "build"
MODULES = [
    "switchback/__init__.py",
    "switchback/provenance.py",
    "switchback/cdshooks/__init__.py",
    "switchback/cdshooks/service.py",
    "switchback/recall/__init__.py",
    "switchback/recall/build.py",
    "switchback/recall/catalog.py",
    "switchback/recall/outreach.py",
    "switchback/recall/response.py",
    "switchback/recall/synthetic.py",
    "switchback/simulate/__init__.py",
    "switchback/simulate/config.py",
    "switchback/simulate/dispensing.py",
    "switchback/simulate/population.py",
    "sim/catalog/products.json",
]
SPACE_README = """---
title: Switchback CDS Hooks demo
emoji: 💊
colorFrom: blue
colorTo: gray
sdk: docker
app_port: 7860
pinned: false
license: mit
short_description: CDS Hooks demo for generic-drug recalls (synthetic data)
---

# Switchback CDS Hooks demo (synthetic data only)

CDS Hooks 2.0 service for pharmacists: `GET /cds-services` (discovery) and
`POST /cds-services/switchback-generic-quality` (`order-select`).

- Synthetic NDCs and **fictional** manufacturers only; no real patient data; no real manufacturer.
- Every signal is a signal for review, not evidence of a quality defect. Not medical advice.
- Source, tests and documentation:
  https://github.com/Gnanasudharsan/switchback-generic-quality-signals
  (`switchback/cdshooks/service.py`, `docs/recall-response.md`).
"""
SMOKE = (
    "from fastapi.testclient import TestClient\n"
    "from switchback.cdshooks.service import app, SERVICE_ID\n"
    "c = TestClient(app)\n"
    "d = c.get('/cds-services').json()\n"
    "assert d['services'][0]['id'] == SERVICE_ID, d\n"
    "print('smoke ok:', SERVICE_ID)\n"
)


def stage() -> Path:
    """Copy the files the service needs into ``BUILD`` and smoke-test the import there."""
    if BUILD.exists():
        shutil.rmtree(BUILD)
    for relative in MODULES:
        target = BUILD / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / relative, target)
    for name in ("Dockerfile", "requirements.txt"):
        shutil.copy2(HERE / name, BUILD / name)
    (BUILD / "README.md").write_text(SPACE_README, encoding="utf-8")
    # The staged folder comes first on sys.path, so the copied modules are the ones imported.
    subprocess.run(  # noqa: S603 (fixed interpreter and fixed script)
        [sys.executable, "-c", SMOKE], cwd=BUILD, check=True, env={"PYTHONPATH": str(BUILD)}
    )
    return BUILD


def upload(space: str) -> str:
    """Create the Space if needed and upload the staged folder; returns the Space URL."""
    from huggingface_hub import HfApi

    from switchback.config import load_settings

    token = load_settings().hf_token
    if token is None:
        raise SystemExit("HF_TOKEN is not set in ~/.switchback/keys.env")
    api = HfApi(token=token.get_secret_value())
    api.create_repo(space, repo_type="space", space_sdk="docker", exist_ok=True)
    api.upload_folder(
        folder_path=str(BUILD),
        repo_id=space,
        repo_type="space",
        commit_message="Deploy Switchback CDS Hooks demo",
        delete_patterns=["*"],
    )
    return f"https://huggingface.co/spaces/{space}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--space", help="Space id, e.g. user/switchback-cds-hooks")
    parser.add_argument("--stage-only", action="store_true")
    args = parser.parse_args()
    stage()
    if args.stage_only:
        return 0
    if not args.space:
        parser.error("--space is required unless --stage-only")
    print("uploaded:", upload(args.space))
    return 0


if __name__ == "__main__":
    sys.exit(main())
