"""Secrets are parsed in-process, masked, and only key NAMES are reported."""

from pathlib import Path

from switchback.config import key_presence, load_settings, parse_env_file

FAKE_SECRET = "fake-test-value-123"  # not a real key


def write_keys(tmp_path: Path) -> Path:
    path = tmp_path / "keys.env"
    path.write_text(
        "# comment\n"
        "export GCP_PROJECT_ID=demo-project\n"
        f'GEMINI_API_KEY="{FAKE_SECRET}"\n'
        "OPENFDA_API_KEY=\n"
        "not a key line\n",
        encoding="utf-8",
    )
    return path


def test_parse_handles_export_quotes_and_comments(tmp_path: Path) -> None:
    values = parse_env_file(write_keys(tmp_path))
    assert values["GCP_PROJECT_ID"] == "demo-project"
    assert values["GEMINI_API_KEY"] == FAKE_SECRET
    assert values["OPENFDA_API_KEY"] == ""


def test_missing_file_gives_empty_mapping(tmp_path: Path) -> None:
    assert parse_env_file(tmp_path / "absent.env") == {}


def test_settings_mask_secrets(tmp_path: Path) -> None:
    settings = load_settings(write_keys(tmp_path))
    assert FAKE_SECRET not in repr(settings)
    assert FAKE_SECRET not in str(settings.model_dump())
    assert settings.gemini_api_key is not None
    assert settings.gemini_api_key.get_secret_value() == FAKE_SECRET
    assert settings.openfda_api_key is None
    assert settings.bq_location == "US"


def test_key_presence_reports_names_only(tmp_path: Path) -> None:
    presence = key_presence(write_keys(tmp_path))
    assert presence["GCP_PROJECT_ID"] is True
    assert presence["OPENFDA_API_KEY"] is False
    assert all(isinstance(value, bool) for value in presence.values())


def test_parsing_does_not_touch_environment(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    load_settings(write_keys(tmp_path))
    import os

    assert "GEMINI_API_KEY" not in os.environ
