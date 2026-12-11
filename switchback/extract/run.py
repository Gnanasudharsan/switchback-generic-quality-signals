"""Run the warning-letter extractor over the dev or test set, resumably (Phase 4).

* Letters are processed in URL order within the chosen set (``results/warning_letter_split.json``).
* One JSON line per finished letter is appended to
  ``data/staged/extract/<model folder>/<prompt version>/<set>.jsonl``; a rerun skips letters
  already there, so the command can be repeated until the set is done (answers are also cached).
* ``<set>_progress.json`` next to it holds counts and the reason the last run stopped.
  ``<set>.complete`` is written when every letter of the set has a line.
* A per-day quota stop (``QuotaExhaustedError``) ends the run cleanly; rerun the same command
  after the quota resets.
* **Test set guard.** The test set runs only with a frozen prompt: the version and SHA-256 in
  ``results/warning_letter_prompt_freeze.json`` must match the prompt file, and both files must
  be committed with no local changes. Freezing is done by ``freeze_prompt`` and committed
  before the first test-set letter.
"""

from __future__ import annotations

import datetime as dt
import json
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

from switchback.extract.llm import (
    GeminiClient,
    LLMError,
    ModelMismatchError,
    OllamaClient,
    QuotaExhaustedError,
    StructuredLLM,
)
from switchback.extract.warning_letters import (
    NORMALIZATION_VERSION,
    PROMPTS_DIR,
    extract_letter,
    load_prompt,
)
from switchback.ingest.paths import STAGED_DIR
from switchback.provenance import REPO_ROOT, current_provenance, write_results

# Pinned model (owner decision R-028, D-018 second amendment): local qwen3:14b in Ollama,
# pinned by digest. The 22 dev letters run earlier on gemini-3.6-flash (U-3) are kept in their
# own folder as an exploratory comparison only.
OLLAMA_NAME = "qwen3:14b"
OLLAMA_DIGEST = "bdbd181c33f2ed1b31c972991882db3cf4d192569092138a7d29e973cd9debe8"
MODEL = f"{OLLAMA_NAME}@{OLLAMA_DIGEST[:12]}"
EXPLORATORY_MODEL = "gemini-3.6-flash"
EXTRACT_DIR = STAGED_DIR / "extract"
SPLIT_FILE = REPO_ROOT / "results" / "warning_letter_split.json"
FREEZE_FILE = REPO_ROOT / "results" / "warning_letter_prompt_freeze.json"


def model_folder(model: str) -> str:
    """Folder name for a model id (``qwen3:14b@bdbd181c33f2`` -> ``qwen3-14b-bdbd181c33f2``)."""
    return model.replace(":", "-").replace("@", "-")


def output_paths(version: str, set_name: str, model: str = MODEL) -> tuple[Path, Path, Path]:
    """(jsonl, progress json, completion marker) for a model, prompt version and set."""
    folder = EXTRACT_DIR / model_folder(model) / version
    return (
        folder / f"{set_name}.jsonl",
        folder / f"{set_name}_progress.json",
        folder / f"{set_name}.complete",
    )


def letters_in_set(set_name: str) -> list[dict[str, Any]]:
    """The staged letters assigned to ``set_name``, sorted by URL."""
    import pyarrow.parquet as pq

    assignment = json.loads(SPLIT_FILE.read_text())["assignment"]
    letters = pq.read_table(STAGED_DIR / "fda_warning_letters" / "letter_text.parquet").to_pylist()
    chosen = [x for x in letters if assignment.get(x["letter_url"]) == set_name]
    return sorted(chosen, key=lambda x: x["letter_url"])


class MixedModelError(RuntimeError):
    """An output file already holds letters extracted by a different model."""


def check_single_model(jsonl: Path, model: str) -> None:
    """Refuse to append to an output written by another model (R-027.1c: no mixing)."""
    if not jsonl.exists():
        return
    models = {json.loads(line)["model"] for line in jsonl.read_text().splitlines() if line}
    if models - {model}:
        raise MixedModelError(
            f"{jsonl} holds output from {sorted(models)}; use a new prompt version folder or move "
            f"the file before running {model}"
        )


def done_urls(jsonl: Path) -> set[str]:
    """Letters already finished in a jsonl output."""
    if not jsonl.exists():
        return set()
    return {json.loads(line)["letter_url"] for line in jsonl.read_text().splitlines() if line}


def _committed_unchanged(path: Path) -> bool:
    """Whether ``path`` is tracked by git and has no uncommitted changes."""
    rel = str(path.relative_to(REPO_ROOT))
    listed = subprocess.run(  # noqa: S603 - fixed git command, repo-relative path
        ["git", "ls-files", "--error-unmatch", rel],  # noqa: S607
        cwd=REPO_ROOT,
        capture_output=True,
        check=False,
    )
    diff = subprocess.run(  # noqa: S603 - fixed git command, repo-relative path
        ["git", "diff", "--quiet", "HEAD", "--", rel],  # noqa: S607
        cwd=REPO_ROOT,
        check=False,
    )
    tracked = listed.returncode == 0
    changed = diff.returncode != 0
    return tracked and not changed


def check_frozen(version: str) -> str:
    """Raise unless ``version`` is the committed frozen prompt; return its hash."""
    if not FREEZE_FILE.exists():
        raise RuntimeError("no frozen prompt: run freeze_prompt and commit it before the test set")
    freeze = json.loads(FREEZE_FILE.read_text())
    _, digest = load_prompt(version)
    if freeze["prompt_version"] != version or freeze["prompt_sha256"] != digest:
        raise RuntimeError(f"prompt {version} ({digest[:12]}) is not the frozen prompt")
    prompt_file = PROMPTS_DIR / f"warning_letter_{version}.md"
    if not (_committed_unchanged(FREEZE_FILE) and _committed_unchanged(prompt_file)):
        raise RuntimeError("frozen prompt and freeze record must be committed and unchanged")
    return digest


def freeze_prompt(version: str) -> dict[str, Any]:
    """Write the freeze record for ``version`` (commit it before running the test set)."""
    _, digest = load_prompt(version)
    record = {
        "prompt_version": version,
        "prompt_file": f"prompts/warning_letter_{version}.md",
        "prompt_sha256": digest,
        "model": MODEL,
        "frozen_at_utc": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        "rule": "No prompt change after the first test-set result (owner R-024.B5).",
    }
    write_results(FREEZE_FILE, record, current_provenance())
    return record


def run_set(
    llm: StructuredLLM,
    set_name: str,
    version: str,
    limit: int | None = None,
    log: Callable[[str], None] = print,
) -> dict[str, Any]:
    """Extract every unfinished letter of a set (up to ``limit``); return the progress record."""
    if set_name not in ("dev", "test"):
        raise ValueError("set must be dev or test")
    if set_name == "test":
        check_frozen(version)
    prompt, digest = load_prompt(version)
    letters = letters_in_set(set_name)
    jsonl, progress_path, marker = output_paths(version, set_name, llm.model)
    jsonl.parent.mkdir(parents=True, exist_ok=True)
    check_single_model(jsonl, llm.model)
    finished = done_urls(jsonl)
    todo = [x for x in letters if x["letter_url"] not in finished]
    if limit is not None:
        todo = todo[:limit]
    log(f"  {set_name}: {len(letters)} letters, {len(finished)} done, running {len(todo)}")
    stop_reason = "finished requested letters"
    for position, letter in enumerate(todo, start=1):
        try:
            record = extract_letter(llm, prompt, letter["text"])
        except QuotaExhaustedError as exc:
            stop_reason = f"daily quota: {exc}"
            log(f"  stopped: {stop_reason}")
            break
        except (LLMError, ModelMismatchError) as exc:
            stop_reason = f"{type(exc).__name__}: {exc}"
            log(f"  stopped: {stop_reason}")
            break
        line = {
            "letter_url": letter["letter_url"],
            "letter_issue_date": str(letter["letter_issue_date"]),
            "set": set_name,
            "prompt_version": version,
            "prompt_sha256": digest,
            "model": llm.model,
            "normalization_version": NORMALIZATION_VERSION,
            **record,
        }
        with jsonl.open("a") as out:
            out.write(json.dumps(line, ensure_ascii=False) + "\n")
        log(f"  {set_name} {len(finished) + position}/{len(letters)}: {record['status']}")
    lines = [json.loads(x) for x in jsonl.read_text().splitlines() if x] if jsonl.exists() else []
    progress = {
        "set": set_name,
        "prompt_version": version,
        "prompt_sha256": digest,
        "model": llm.model,
        "normalization_version": NORMALIZATION_VERSION,
        "letters_in_set": len(letters),
        "letters_done": len(lines),
        "ok": sum(x["status"] == "ok" for x in lines),
        "rejected": sum(x["status"] == "rejected" for x in lines),
        "last_stop_reason": stop_reason,
        "updated_at_utc": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        "resume_command": f"uv run switchback extract-letters --set {set_name} --prompt {version}",
    }
    progress_path.write_text(json.dumps(progress, indent=2))
    if len(lines) == len(letters):
        marker.write_text(progress["updated_at_utc"])
    return progress


def gemini_client(log: Callable[[str], None]) -> GeminiClient:
    """The pinned Gemini client, with the key read inside the process."""
    from switchback.config import load_settings

    settings = load_settings()
    if settings.gemini_api_key is None:
        raise RuntimeError("GEMINI_API_KEY not set")
    return GeminiClient(settings.gemini_api_key.get_secret_value(), EXPLORATORY_MODEL, log=log)


def ollama_client(log: Callable[[str], None]) -> OllamaClient:
    """The pinned local model (Ollama must be running: ``ollama serve``)."""
    return OllamaClient(OLLAMA_NAME, OLLAMA_DIGEST, log=log)
