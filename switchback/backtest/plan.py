"""Every analysis Phase 5 must report, where it was required, and what computes it.

The registry is checked by unit tests against ``design.SPECS_BY_ID``, so an analysis cannot be
dropped silently. ``computed_by`` lists the analysis specs (``design.py``) that produce it, or
``primary:<part>`` for a part of the primary results; ``functions`` names the code.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Analysis:
    """One required analysis."""

    analysis_id: str
    required_by: str
    description: str
    computed_by: str
    functions: str


ANALYSES: tuple[Analysis, ...] = (
    Analysis("hit_rate", "protocol 7.1", "H_E, composite, Wilson 95% CI", "primary",
             "metrics.hit_rate; analysis.signal_metrics"),
    Analysis("false_alarms", "protocol 7.2; D-019", "H_C (controls alarming at least once in "
             "W), Wilson CI; false alarms per control product-year; secondary: all alarms per "
             "control (repeats counted)", "primary",
             "metrics.hit_rate; metrics.false_alarms_per_product_year; "
             "metrics.alarms_per_control"),
    Analysis("excess_hit_rate", "protocol 7.3, 8", "Delta = H_E - H_C with firm-cluster "
             "bootstrap 95% CI (10,000, seed 20261208)", "primary",
             "metrics.cluster_bootstrap_delta"),
    Analysis("primary_test", "protocol 8", "Matched-set permutation p for the composite "
             "(10,000, seed 20261208); decision rule; minimum detectable Delta; fewer than 20 "
             "assessable events -> descriptive only", "primary",
             "metrics.permutation_p; metrics.decision; metrics.minimum_detectable_delta"),
    Analysis("lead_time", "protocol 7.4; D-014", "Median lead time among hits with cluster "
             "bootstrap CI: data date (primary) and availability-adjusted", "primary",
             "metrics.lead_time_summary (use_available)"),
    Analysis("per_signal", "protocol 7.5, 8", "H_E, H_C, Delta, lead time per S1-S5 and S3b; "
             "Holm over the five S1-S5 permutation p-values", "primary",
             "analysis.unit_signals; analysis.evaluate; metrics.holm"),
    Analysis("timelines", "protocol 7.6", "Per-event timeline charts", "primary",
             "timelines.render; run.write_timelines"),
    Analysis("insufficient_data", "protocol 6; D-015", "Units not assessable per signal, its own "
             "category; events without any firm-level FAERS series (383 expected)",
             "primary:insufficient_data", "analysis.signal_metrics; run.assemble"),
    Analysis("s5_without_inspections", "D-016; owner R-017.3", "S5 and the composite without "
             "inspections (required, inspection-date bias)", "primary:S5_no_inspections",
             "analysis.s5_result(include_inspections=False); analysis.unit_signals"),
    Analysis("recall_set_current", "D-017; owner R-019.1", "Current-directory set (377) vs "
             "recovered primary (684); conclusion changes", "recall_set_current",
             "units.build_units; analysis.conclusion_changes"),
    Analysis("too_long_events", "D-015; owner R-022.1", "Primary with and without the 37 events "
             "in too-long ingredients, and without the 22 directly affected",
             "without_37_too_long_ingredient_events, without_22_directly_affected_events",
             "run.event_flags; units.subset_filter"),
    Analysis("sa1_thresholds", "protocol 9; R-027.3", "S1 0.95/0.999; S2 MGPS EB05 1.5/3; S3 "
             "ARL0 52/208; S4 2/4 SD",
             "sa1_s1_p095, sa1_s1_p0999, sa1_s2_mgps_eb05_1.5, sa1_s2_mgps_eb05_3, sa1_s3_arl52, "
             "sa1_s3_arl208, sa1_s4_2sd, sa1_s4_4sd",
             "bq_steps.run_s1; bq_steps.run_mgps; cusum.decision_limit; fired_quarters"),
    Analysis("sa2_windows", "protocol 9", "W = 26 and W = 104 (B -156..-105)", "sa2_w26, sa2_w104",
             "design.Windows"),
    Analysis("sa3_publicity", "protocol 9; owner R-044.2", "Publicity / stimulated reporting: "
             "ingredient-wide FAERS surge, FDA drug safety communication naming the ingredient "
             "(press announcements and media not captured), nitrosamine reason",
             "sa3_publicity_excluded", "run.surge; run.dsc_dates; dsc_match.ingredients_named"),
    Analysis("sa4_report_date", "protocol 9", "Index date = first report date", "sa4_report_date",
             "units.index_date"),
    Analysis("sa5_subgroups", "protocol 9", "Patient-perceptible vs other primary reasons",
             "sa5_patient_perceptible, sa5_other_reasons", "units.PATIENT_PERCEPTIBLE"),
    Analysis("sa6_fractional", "protocol 9; D-009", "Fractional FAERS attribution",
             "sa6_fractional_attribution", "not computable"),
    Analysis("sa7_serious_consumer", "protocol 9", "Serious-only; consumer-only",
             "sa7_serious, sa7_consumer", "analysis.SCOPE_VARIANTS"),
    Analysis("sa8_mgps_prr", "protocol 9; ADR 0002; D-020", "MGPS EB05 >= 2 (N >= 3); PRR",
             "sa8_mgps, sa8_prr", "bq_steps.run_mgps; mgps.fit; disproportionality.prr_signal"),
    Analysis("sa9_sham_dates", "protocol 9", "Sham index dates", "sa9_sham_dates",
             "units.build_sham_units; run.sham_comparison"),
    Analysis("sa10_arima_options", "protocol 9", "ARIMA_PLUS without cleaning",
             "sa10_arima_no_cleaning", "arima.model_sql(sa10=True)"),
    Analysis("sa11_dedup", "D-012", "latest_version_dedup vs api_equivalent for the bulk series; "
             "unit-level and conclusion changes for affected events and controls",
             "sa11_dedup_counting, sa12_per_name", "analysis.unit_level_changes"),
    Analysis("sa12_per_name", "D-015", "Per-name vs firm-level attribution; unit-level and "
             "conclusion changes", "sa12_per_name", "analysis.unit_level_changes"),
    Analysis("sa13_s5_drug_quality_letters_oai", "owner R-045; D-025",
             "S5 and the composite with only drug-quality (CGMP) warning letters and OAI "
             "inspections; conclusion changes", "sa13_s5_drug_quality_letters_oai",
             "analysis.s5_result, analysis.in_s5_scope, analysis.conclusion_changes"),
    Analysis("sa14_resolved_event_firms", "owner R-045; D-025",
             "Primary restricted to matched sets whose event firm is resolved for S5; "
             "conclusion changes", "sa14_resolved_event_firms",
             "units.subset_filter, analysis.conclusion_changes"),
)  # fmt: skip


def required_ids() -> set[str]:
    """IDs of every registered analysis."""
    return {a.analysis_id for a in ANALYSES}
