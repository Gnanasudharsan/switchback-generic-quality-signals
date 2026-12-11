"""Every analysis Phase 5 must report, with where it was required (protocol, deviations, owner).

The registry is checked by a unit test, so an analysis cannot be dropped silently. Nothing here
runs on real data; ``status`` says whether the code to compute it exists.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Analysis:
    """One required analysis."""

    analysis_id: str
    required_by: str
    description: str
    status: str  # implemented | needs_warehouse_run | not_computable


ANALYSES: tuple[Analysis, ...] = (
    Analysis("primary_composite", "protocol 7.3, 8", "Composite Delta, cluster bootstrap CI, "
             "matched-set permutation p, decision rule, minimum detectable Delta", "implemented"),
    Analysis("per_signal_S1_S5", "protocol 7.5, 8", "Per-signal H_E, H_C, Delta, lead time; "
             "Holm over S1-S5", "implemented"),
    Analysis("S3b_maxsprt", "protocol 6", "Continuous Poisson MaxSPRT, exploratory",
             "implemented"),
    Analysis("lead_time", "protocol 7.4", "Median lead time among hits, data-date and "
             "availability-adjusted, cluster bootstrap CI", "implemented"),
    Analysis("false_alarms", "protocol 7.2", "False-alarm proportion and per product-year",
             "implemented"),
    Analysis("insufficient_data_counts", "protocol 6; D-015", "Units where each signal is not "
             "assessable, reported as its own category (383 primary events lack any FAERS "
             "series)", "implemented"),
    Analysis("SA1_thresholds", "protocol 9", "Alternative thresholds: S1 0.95/0.999, S3 ARL0 "
             "52/208, S4 2/4 SD are parameters; the S2 part uses MGPS EB05 >= 1.5 and >= 3 "
             "(signals/mgps.py, R-027.3)", "needs_warehouse_run"),
    Analysis("SA2_windows", "protocol 9", "W = 26 and 104 weeks", "needs_warehouse_run"),
    Analysis("SA3_publicity", "protocol 9", "Exclude publicity/stimulated reporting",
             "needs_warehouse_run"),
    Analysis("SA4_report_date", "protocol 9", "Index date = report_date", "needs_warehouse_run"),
    Analysis("SA5_subgroups", "protocol 9", "Patient-perceptible reasons vs other",
             "needs_warehouse_run"),
    Analysis("SA6_fractional", "protocol 9; D-009", "Fractional FAERS attribution",
             "not_computable"),
    Analysis("SA7_serious_consumer", "protocol 9", "Serious-only and consumer-only FAERS",
             "needs_warehouse_run"),
    Analysis("SA8_mgps_prr", "protocol 9; ADR 0002", "MGPS EB05 and PRR instead of the IC; "
             "both implemented (signals/mgps.py, disproportionality.prr_signal)",
             "needs_warehouse_run"),
    Analysis("SA9_sham_dates", "protocol 9", "Sham index dates", "needs_warehouse_run"),
    Analysis("SA10_arima_options", "protocol 9", "ARIMA_PLUS without cleaning", "implemented"),
    Analysis("SA11_bulk_dedup", "D-012", "latest_version_dedup vs api_equivalent for bulk "
             "series; report whether any conclusion changes", "needs_warehouse_run"),
    Analysis("SA12_per_name_attribution", "D-015", "Per-name vs firm-level FAERS attribution; "
             "report whether any conclusion changes", "needs_warehouse_run"),
    Analysis("S5_without_inspections", "D-016; owner R-017.3", "Composite and S5 without "
             "inspections (required)", "implemented"),
    Analysis("recall_set_current", "D-017; owner R-019.1", "Current-directory recall set (377 "
             "events) vs recovered primary (684); report whether any conclusion changes",
             "needs_warehouse_run"),
    Analysis("without_37_too_long_events", "D-015; owner R-022.1", "Primary results with and "
             "without the 37 events in the too-long FAERS ingredients; also the 22 directly "
             "affected; limitation: mostly multi-manufacturer OTC, exclusion not random",
             "needs_warehouse_run"),
    Analysis("inspection_date_bias", "D-016", "Inspection end date used for S5 timing; bias "
             "toward earlier signals stated", "implemented"),
)  # fmt: skip


def required_ids() -> set[str]:
    """IDs of every registered analysis."""
    return {a.analysis_id for a in ANALYSES}
