"""Parsing of Dataform run output (switchback.models)."""

from __future__ import annotations

from switchback.models import count_actions


def test_count_actions_reads_colored_output() -> None:
    log = (
        "\x1b[32mTable created: \x1b[0m sb_staging.a [table]\n"
        "Table created:  sb_marts.b [table]\n"
        "\x1b[32mAssertion passed: \x1b[0m x\n"
        "Assertion failed:  y\n"
        "  bigquery error: Assertion failed: query returned 3 row(s).\n"
    )
    assert count_actions(log) == {
        "tables_created": 2,
        "tables_failed": 0,
        "assertions_passed": 1,
        "assertions_failed": 1,
    }


def test_redact_keeps_full_text() -> None:
    from types import SimpleNamespace
    from typing import Any

    from pydantic import SecretStr

    from switchback.models import redact

    settings: Any = SimpleNamespace(
        gcp_project_id="proj-1", openfda_api_key=SecretStr("k123"), gemini_api_key=None,
        hf_token=SecretStr(""),
    )  # fmt: skip
    text = "x" * 500 + " proj-1 k123"
    out = redact(text, settings)
    assert out == "x" * 500 + " [redacted] [redacted]"


def test_wilson_interval_brackets_the_rate() -> None:
    from switchback.models import wilson

    low, high = wilson(20, 12064) or [0.0, 0.0]
    assert low < 20 / 12064 < high
    assert round(low, 4) == 0.0011 and round(high, 4) == 0.0026
    assert wilson(0, 0) is None


def test_recovered_set_is_primary_only_if_both_checks_pass() -> None:
    from switchback.models import choose_primary

    assert choose_primary(True, True) == "recovered"
    assert choose_primary(True, False) == "current"
    assert choose_primary(False, True) == "current"
    assert choose_primary(False, False) == "current"
