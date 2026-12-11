"""Runtime configuration and secret handling.

Secrets live in ``~/.switchback/keys.env`` (outside the repo). They are parsed inside the
process only and never exported to the environment, printed, or logged. Values are wrapped
in ``pydantic.SecretStr`` so an accidental ``print(settings)`` shows ``**********``.
"""

from __future__ import annotations

import os
from pathlib import Path

from pydantic import BaseModel, ConfigDict, SecretStr

DEFAULT_KEYS_FILE = Path.home() / ".switchback" / "keys.env"

# Names (never values) of the variables Switchback expects in keys.env.
REQUIRED_KEY_NAMES: tuple[str, ...] = ("GCP_PROJECT_ID", "OPENFDA_API_KEY", "GEMINI_API_KEY")
OPTIONAL_KEY_NAMES: tuple[str, ...] = ("BQ_LOCATION", "HF_TOKEN", "GROQ_API_KEY")


def keys_file_path() -> Path:
    """Return the keys file path, overridable with ``SWITCHBACK_KEYS_FILE`` (used by tests)."""
    override = os.environ.get("SWITCHBACK_KEYS_FILE")
    return Path(override) if override else DEFAULT_KEYS_FILE


def parse_env_file(path: Path) -> dict[str, str]:
    """Parse ``KEY=value`` lines (optional ``export`` prefix, quotes, ``#`` comments).

    The parsed mapping is returned to the caller only; nothing is written to ``os.environ``.
    """
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        name, _, value = line.partition("=")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        values[name.strip()] = value
    return values


class Settings(BaseModel):
    """Typed settings. Secret fields are ``SecretStr``; call ``.get_secret_value()`` at use."""

    model_config = ConfigDict(frozen=True)

    gcp_project_id: str | None = None
    bq_location: str = "US"
    openfda_api_key: SecretStr | None = None
    gemini_api_key: SecretStr | None = None
    groq_api_key: SecretStr | None = None
    hf_token: SecretStr | None = None


def load_settings(path: Path | None = None) -> Settings:
    """Load settings from the keys file. Missing keys become ``None``."""
    values = parse_env_file(path or keys_file_path())

    def secret(name: str) -> SecretStr | None:
        value = values.get(name)
        return SecretStr(value) if value else None

    return Settings(
        gcp_project_id=values.get("GCP_PROJECT_ID") or None,
        bq_location=values.get("BQ_LOCATION") or "US",
        openfda_api_key=secret("OPENFDA_API_KEY"),
        gemini_api_key=secret("GEMINI_API_KEY"),
        groq_api_key=secret("GROQ_API_KEY"),
        hf_token=secret("HF_TOKEN"),
    )


def key_presence(path: Path | None = None) -> dict[str, bool]:
    """Report which expected variable NAMES have a non-empty value. Never returns values."""
    values = parse_env_file(path or keys_file_path())
    names = REQUIRED_KEY_NAMES + OPTIONAL_KEY_NAMES
    return {name: bool(values.get(name)) for name in names}
