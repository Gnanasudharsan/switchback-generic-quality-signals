"""Spike harness behavior that does not need the network."""

from pydantic import SecretStr

from switchback.config import Settings
from switchback.feasibility import SpikeResult, run_spikes, scrub, spike_gemini, spike_openfda


def test_scrub_removes_secret_values() -> None:
    settings = Settings(gemini_api_key=SecretStr("s3cr3t"))
    assert "s3cr3t" not in scrub("bad request for key=s3cr3t", settings)


def test_key_spikes_fail_cleanly_without_keys() -> None:
    settings = Settings()
    assert spike_openfda(settings).passed is False
    assert spike_gemini(settings).passed is False


def test_exceptions_are_recorded_and_scrubbed() -> None:
    settings = Settings(openfda_api_key=SecretStr("s3cr3t"))

    def spike_boom(_: Settings) -> SpikeResult:
        raise RuntimeError("leaked s3cr3t")

    results = run_spikes(settings, (spike_boom,))
    assert results[0].name == "boom"
    assert results[0].passed is False
    assert "s3cr3t" not in results[0].detail


def test_nothing_runs_after_dml_check_fails() -> None:
    calls: list[str] = []

    def spike_bq_dml_blocked(_: Settings) -> SpikeResult:
        return SpikeResult(name="bq_dml_blocked", passed=False, detail="DML succeeded")

    def spike_after(_: Settings) -> SpikeResult:
        calls.append("after")
        return SpikeResult(name="after", passed=True, detail="")

    results = run_spikes(Settings(), (spike_bq_dml_blocked, spike_after))
    assert calls == []
    assert len(results) == 1
