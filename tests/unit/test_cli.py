"""CLI smoke tests."""

from pathlib import Path

from typer.testing import CliRunner

from switchback.cli.main import app

runner = CliRunner()


def test_version() -> None:
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0


def test_doctor_never_prints_values(tmp_path: Path, monkeypatch) -> None:
    keys = tmp_path / "keys.env"
    keys.write_text("GEMINI_API_KEY=very-secret-value\n", encoding="utf-8")
    monkeypatch.setenv("SWITCHBACK_KEYS_FILE", str(keys))
    result = runner.invoke(app, ["doctor"])
    assert result.exit_code == 0
    assert "very-secret-value" not in result.output
    assert "GEMINI_API_KEY" in result.output
