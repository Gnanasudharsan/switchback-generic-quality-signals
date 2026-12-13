"""Stage and deploy the CDS Hooks demo service (Phase 8; synthetic data only).

The deployed folder holds only what ``switchback.cdshooks.service`` imports: a handful of
``switchback`` modules and the synthetic catalog (``sim/catalog/products.json``). No real data and
no secrets. The staged folder is smoke-tested in a subprocess before any deploy.

Targets:

- ``vercel`` (used; ADR 0007): a Vercel Python function. ``api/index.py`` exposes the FastAPI
  ``app``; ``vercel.json`` routes every path to it. Deployed with the Vercel CLI, which uses its
  own login (no token in this repo).
- ``hf``: a Hugging Face Docker Space (``Dockerfile``). Not used: Docker Spaces on free CPU need a
  paid plan since 2026 (402 on create, R-049).

Usage::

    uv run python infra/cds_service/deploy.py --stage-only
    uv run python infra/cds_service/deploy.py --target vercel --project switchback-cds-hooks
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

from switchback.provenance import REPO_ROOT

HERE = REPO_ROOT / "infra" / "cds_service"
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
README = """# Switchback CDS Hooks demo (synthetic data only)

CDS Hooks 2.0 service for pharmacists: `GET /cds-services` (discovery) and
`POST /cds-services/switchback-generic-quality` (`order-select`).

- Synthetic NDCs and fictional manufacturers only; no real patient data; no real manufacturer.
- Every signal is a signal for review, not evidence of a quality defect. Not medical advice.
- Source and tests: https://github.com/Gnanasudharsan/switchback-generic-quality-signals
"""
VERCEL_ENTRY = '''"""Vercel entry point: the Switchback CDS Hooks FastAPI app (synthetic demo)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from switchback.cdshooks.service import app  # noqa: E402

__all__ = ["app"]
'''
VERCEL_CONFIG = {
    "rewrites": [{"source": "/(.*)", "destination": "/api/index"}],
    "functions": {"api/index.py": {"includeFiles": "{switchback,sim}/**"}},
}
SMOKE = (
    "from fastapi.testclient import TestClient\n"
    "from switchback.cdshooks.service import app, SERVICE_ID\n"
    "c = TestClient(app)\n"
    "d = c.get('/cds-services').json()\n"
    "assert d['services'][0]['id'] == SERVICE_ID, d\n"
    "print('smoke ok:', SERVICE_ID)\n"
)


def stage(target: str) -> Path:
    """Copy the files the service needs into ``BUILD`` and smoke-test the import there."""
    if BUILD.exists():
        shutil.rmtree(BUILD)
    for relative in MODULES:
        destination = BUILD / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / relative, destination)
    shutil.copy2(HERE / "requirements.txt", BUILD / "requirements.txt")
    (BUILD / "README.md").write_text(README, encoding="utf-8")
    if target == "hf":
        shutil.copy2(HERE / "Dockerfile", BUILD / "Dockerfile")
    else:
        (BUILD / "api").mkdir()
        (BUILD / "api" / "index.py").write_text(VERCEL_ENTRY, encoding="utf-8")
        (BUILD / "vercel.json").write_text(json.dumps(VERCEL_CONFIG, indent=2), encoding="utf-8")
        (BUILD / ".python-version").write_text("3.12\n", encoding="utf-8")
    # The staged folder comes first on sys.path, so the copied modules are the ones imported.
    subprocess.run(  # noqa: S603 (fixed interpreter and fixed script)
        [sys.executable, "-c", SMOKE], cwd=BUILD, check=True, env={"PYTHONPATH": str(BUILD)}
    )
    return BUILD


def deploy_vercel(project: str) -> None:
    """Deploy the staged folder to Vercel production under ``project`` (CLI login)."""
    vercel = shutil.which("vercel")
    if vercel is None:
        raise SystemExit("Vercel CLI not found")
    for arguments in (["link", "--yes", "--project", project], ["deploy", "--prod", "--yes"]):
        subprocess.run([vercel, *arguments], cwd=BUILD, check=True)  # noqa: S603 (fixed CLI)


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--target", choices=["vercel", "hf"], default="vercel")
    parser.add_argument("--project", default="switchback-cds-hooks")
    parser.add_argument("--stage-only", action="store_true")
    args = parser.parse_args()
    stage(args.target)
    if args.stage_only:
        return 0
    if args.target == "hf":
        raise SystemExit("HF Docker Spaces need a paid plan; see ADR 0007")
    deploy_vercel(args.project)
    return 0


if __name__ == "__main__":
    sys.exit(main())
