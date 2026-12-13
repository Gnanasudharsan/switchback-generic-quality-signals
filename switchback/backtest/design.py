"""Every analysis the backtest runs, as data (protocol-v1 Sections 6-9, D-011 to D-023).

An ``Spec`` says how units are built (recall set, index date, sham dates), which FAERS series
feed S1-S3 (attribution, counting rule, report scope), which windows apply, the thresholds, and
which matched sets enter the metrics (``subset``). The primary analysis is ``PRIMARY``; every
sensitivity analysis changes exactly the fields its protocol row names. Nothing here depends on
outcome data: the registry is fixed before the real-data run (tag ``analysis-v1``).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any


@dataclass(frozen=True)
class Windows:
    """Baseline B and detection W, in weeks relative to the index date (week -1 ends t0 - 1)."""

    baseline: tuple[int, int]
    detection: tuple[int, int]

    @property
    def detection_weeks(self) -> int:
        return self.detection[1] - self.detection[0] + 1

    def blocks(self) -> list[tuple[int, int]]:
        """Non-overlapping 13-week S2 blocks covering W (4 for the primary 52 weeks)."""
        start, end = self.detection
        return [(s, min(s + 12, end)) for s in range(start, end + 1, 13)]

    def baseline_quarters(self) -> tuple[int, int]:
        """SDUD quarters matching B: -8..-5 for weeks -104..-53, -12..-9 for -156..-105."""
        return self.baseline[0] // 13, (self.baseline[1] + 1) // 13 - 1

    def detection_quarters(self) -> tuple[int, int]:
        """SDUD quarters matching W: -4..-1 for 52 weeks, -2..-1 for 26, -8..-1 for 104."""
        return self.detection[0] // 13, -1


PRIMARY_WINDOWS = Windows((-104, -53), (-52, -1))
W26 = Windows((-104, -53), (-26, -1))  # SA2: shorter W, baseline unchanged (D-023)
W104 = Windows((-156, -105), (-104, -1))  # SA2: baseline shifted to weeks -156..-105
POST = (0, 12)  # descriptive only


@dataclass(frozen=True)
class Spec:
    """One analysis: how to build units, compute signals and choose matched sets."""

    analysis_id: str
    required_by: str
    description: str
    recall_set: str = "recovered"  # recovered (primary, D-017) | current
    index_date: str = "t0"  # t0 = recall initiation | report_date (SA4)
    sham: bool = False  # SA9: events at placebo dates, no controls
    windows: Windows = PRIMARY_WINDOWS
    attribution: str = "firm_unique"  # firm_unique (D-015) | name_unique (SA12)
    counting: str = "api_equivalent"  # api_equivalent (D-012) | latest_version_dedup (SA11)
    report_scope: str = "all"  # all | serious | consumer (SA7)
    s1_threshold: float = 0.99
    s1_clean: bool = True  # SA10 turns spike cleaning and step adjustment off
    s2_method: str = "ic"  # ic (primary) | mgps (SA1 S2 part, SA8) | prr (SA8)
    s2_mgps_threshold: float = 2.0
    s3_arl: float = 104.0
    s4_sd: float = 3.0
    subset: str = "all"  # matched sets kept for the metrics (see units.subset_filter)
    s5_scope: str = "all"  # all | drug_quality_letters_oai (SA13, D-024)
    exploratory: bool = True

    @property
    def unit_build(self) -> tuple[str, str, bool]:
        """Analyses with the same unit build share units (and their control draws)."""
        return (self.recall_set, self.index_date, self.sham)

    @property
    def series_key(self) -> tuple[str, str, str]:
        """Which FAERS series feed S1-S3."""
        return (self.attribution, self.counting, self.report_scope)

    @property
    def s1_model_key(self) -> tuple[object, ...]:
        """Analyses with the same key share one ARIMA_PLUS model (thresholds and W differ only
        at detection time)."""
        return (*self.unit_build, *self.series_key, self.windows.baseline, self.s1_clean)


PRIMARY = Spec("primary", "protocol 6-8", "Primary analysis", exploratory=False)


def _sa(analysis_id: str, required_by: str, description: str, **changes: Any) -> Spec:
    return replace(
        PRIMARY,
        analysis_id=analysis_id,
        required_by=required_by,
        description=description,
        exploratory=True,
        **changes,
    )


SENSITIVITY: tuple[Spec, ...] = (
    _sa(
        "recall_set_current",
        "D-017; owner R-019.1",
        "Current-directory recall set (377 events)",
        recall_set="current",
    ),
    _sa(
        "without_37_too_long_ingredient_events",
        "D-015; owner R-022.1",
        "Primary without matched sets of the 37 events in too-long FAERS ingredients",
        subset="without_too_long_ingredients",
    ),
    _sa(
        "without_22_directly_affected_events",
        "D-015; owner R-022.1",
        "Primary without matched sets of the 22 events with a too-long series of their own",
        subset="without_too_long_series",
    ),
    _sa("sa1_s1_p095", "protocol 9 SA1", "S1 anomaly probability 0.95", s1_threshold=0.95),
    _sa("sa1_s1_p0999", "protocol 9 SA1", "S1 anomaly probability 0.999", s1_threshold=0.999),
    _sa(
        "sa1_s2_mgps_eb05_1.5",
        "protocol 9 SA1; R-027.3",
        "S2 as MGPS, EB05 >= 1.5 and N >= 3",
        s2_method="mgps",
        s2_mgps_threshold=1.5,
    ),
    _sa(
        "sa1_s2_mgps_eb05_3",
        "protocol 9 SA1; R-027.3",
        "S2 as MGPS, EB05 >= 3 and N >= 3",
        s2_method="mgps",
        s2_mgps_threshold=3.0,
    ),
    _sa("sa1_s3_arl52", "protocol 9 SA1", "S3 in-control ARL 52 weeks", s3_arl=52.0),
    _sa("sa1_s3_arl208", "protocol 9 SA1", "S3 in-control ARL 208 weeks", s3_arl=208.0),
    _sa("sa1_s4_2sd", "protocol 9 SA1", "S4 fall > 2 SD", s4_sd=2.0),
    _sa("sa1_s4_4sd", "protocol 9 SA1", "S4 fall > 4 SD", s4_sd=4.0),
    _sa("sa2_w26", "protocol 9 SA2", "W = 26 weeks (B unchanged)", windows=W26),
    _sa("sa2_w104", "protocol 9 SA2", "W = 104 weeks, B = weeks -156..-105", windows=W104),
    _sa(
        "sa3_publicity_excluded",
        "protocol 9 SA3; owner R-044.2",
        "Exclude matched sets with ingredient-wide FAERS surge (a), an FDA drug safety "
        "communication naming the ingredient in W (b; partial, no press announcements), or a "
        "nitrosamine recall reason (c)",
        subset="without_publicity",
    ),
    _sa(
        "sa4_report_date",
        "protocol 9 SA4",
        "Index date = first enforcement report date",
        index_date="report_date",
    ),
    _sa(
        "sa5_patient_perceptible",
        "protocol 9 SA5",
        "Events whose primary recall reason is patient-perceptible",
        subset="patient_perceptible",
    ),
    _sa(
        "sa5_other_reasons",
        "protocol 9 SA5",
        "Events with other primary recall reasons",
        subset="other_reasons",
    ),
    _sa("sa7_serious", "protocol 9 SA7", "FAERS serious reports only", report_scope="serious"),
    _sa("sa7_consumer", "protocol 9 SA7", "FAERS consumer-reported only", report_scope="consumer"),
    _sa("sa8_mgps", "protocol 9 SA8", "S2 as MGPS, EB05 >= 2 and N >= 3", s2_method="mgps"),
    _sa("sa8_prr", "protocol 9 SA8", "S2 as PRR >= 2, a >= 3, chi-squared >= 4", s2_method="prr"),
    _sa("sa9_sham_dates", "protocol 9 SA9", "Events re-analyzed at placebo index dates", sham=True),
    _sa(
        "sa10_arima_no_cleaning",
        "protocol 9 SA10",
        "ARIMA_PLUS without spike cleaning and step-change adjustment",
        s1_clean=False,
    ),
    _sa(
        "sa11_dedup_counting",
        "D-012",
        "Per-name attribution with latest-version dedup counts "
        "for the bulk series (compared with sa12_per_name)",
        attribution="name_unique",
        counting="latest_version_dedup",
    ),
    _sa("sa12_per_name", "D-015", "Per-name FAERS attribution", attribution="name_unique"),
    # Added by D-025 (owner R-045) before any outcome result existed (the analysis-v1 run
    # was stopped without results, D-024); part of analysis-v1.1.
    _sa(
        "sa13_s5_drug_quality_letters_oai",
        "owner R-045; D-025",
        "S5 counts only the 638 in-scope drug-quality (CGMP) warning letters and OAI "
        "inspections (no import alerts, no other letters)",
        s5_scope="drug_quality_letters_oai",
    ),
    _sa(
        "sa14_resolved_event_firms",
        "owner R-045; D-025",
        "Primary restricted to matched sets whose event firm is resolved for S5",
        subset="resolved_event_firm",
    ),
)

NOT_COMPUTABLE: dict[str, str] = {
    "sa6_fractional_attribution": "Not computable with aggregate FAERS access (D-009).",
}

ALL_SPECS: tuple[Spec, ...] = (PRIMARY, *SENSITIVITY)
SPECS_BY_ID: dict[str, Spec] = {s.analysis_id: s for s in ALL_SPECS}

# Signals reported per analysis. "S5_no_inspections" and "Any_no_inspections" are the required
# D-016 analysis (S5 and the composite without inspections), reported inside every analysis.
COMPONENTS: tuple[str, ...] = ("S1", "S2", "S3", "S4", "S5")
REPORTED_SIGNALS: tuple[str, ...] = (
    "Any",
    "S1",
    "S2",
    "S3",
    "S4",
    "S5",
    "S3b",
    "S5_no_inspections",
    "Any_no_inspections",
)
SOURCE_OF: dict[str, str] = {
    "S1": "faers",
    "S2": "faers",
    "S3": "faers",
    "S3b": "faers",
    "S4": "sdud",
    "S5": "regulatory",
    "S5_no_inspections": "regulatory",
}
