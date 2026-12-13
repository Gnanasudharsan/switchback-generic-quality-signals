# Backtest analysis map (analysis-v1.1)

Every pre-registered metric and every required sensitivity analysis, mapped to the code that
computes it. Generated from `switchback/backtest/plan.py` and `switchback/backtest/design.py`
before the `analysis-v1` tag (updated for `analysis-v1.1`: D-024, D-025) and before any outcome data was computed. Operational details are
in D-019 and D-023.

## Required analyses

| ID | Required by | What | Analysis specs | Functions |
|---|---|---|---|---|
| `hit_rate` | protocol 7.1 | H_E, composite, Wilson 95% CI | primary | metrics.hit_rate; analysis.signal_metrics |
| `false_alarms` | protocol 7.2; D-019 | H_C (controls alarming at least once in W), Wilson CI; false alarms per control product-year; secondary: all alarms per control (repeats counted) | primary | metrics.hit_rate; metrics.false_alarms_per_product_year; metrics.alarms_per_control |
| `excess_hit_rate` | protocol 7.3, 8 | Delta = H_E - H_C with firm-cluster bootstrap 95% CI (10,000, seed 20261208) | primary | metrics.cluster_bootstrap_delta |
| `primary_test` | protocol 8 | Matched-set permutation p for the composite (10,000, seed 20261208); decision rule; minimum detectable Delta; fewer than 20 assessable events -> descriptive only | primary | metrics.permutation_p; metrics.decision; metrics.minimum_detectable_delta |
| `lead_time` | protocol 7.4; D-014 | Median lead time among hits with cluster bootstrap CI: data date (primary) and availability-adjusted | primary | metrics.lead_time_summary (use_available) |
| `per_signal` | protocol 7.5, 8 | H_E, H_C, Delta, lead time per S1-S5 and S3b; Holm over the five S1-S5 permutation p-values | primary | analysis.unit_signals; analysis.evaluate; metrics.holm |
| `timelines` | protocol 7.6 | Per-event timeline charts | primary | timelines.render; run.write_timelines |
| `insufficient_data` | protocol 6; D-015 | Units not assessable per signal, its own category; events without any firm-level FAERS series (383 expected) | primary:insufficient_data | analysis.signal_metrics; run.assemble |
| `s5_without_inspections` | D-016; owner R-017.3 | S5 and the composite without inspections (required, inspection-date bias) | primary:S5_no_inspections | analysis.s5_result(include_inspections=False); analysis.unit_signals |
| `recall_set_current` | D-017; owner R-019.1 | Current-directory set (377) vs recovered primary (684); conclusion changes | recall_set_current | units.build_units; analysis.conclusion_changes |
| `too_long_events` | D-015; owner R-022.1 | Primary with and without the 37 events in too-long ingredients, and without the 22 directly affected | without_37_too_long_ingredient_events, without_22_directly_affected_events | run.event_flags; units.subset_filter |
| `sa1_thresholds` | protocol 9; R-027.3 | S1 0.95/0.999; S2 MGPS EB05 1.5/3; S3 ARL0 52/208; S4 2/4 SD | sa1_s1_p095, sa1_s1_p0999, sa1_s2_mgps_eb05_1.5, sa1_s2_mgps_eb05_3, sa1_s3_arl52, sa1_s3_arl208, sa1_s4_2sd, sa1_s4_4sd | bq_steps.run_s1; bq_steps.run_mgps; cusum.decision_limit; fired_quarters |
| `sa2_windows` | protocol 9 | W = 26 and W = 104 (B -156..-105) | sa2_w26, sa2_w104 | design.Windows |
| `sa3_publicity` | protocol 9; owner R-044.2 | Publicity / stimulated reporting: ingredient-wide FAERS surge, FDA drug safety communication naming the ingredient (press announcements and media not captured), nitrosamine reason | sa3_publicity_excluded | run.surge; run.dsc_dates; dsc_match.ingredients_named |
| `sa4_report_date` | protocol 9 | Index date = first report date | sa4_report_date | units.index_date |
| `sa5_subgroups` | protocol 9 | Patient-perceptible vs other primary reasons | sa5_patient_perceptible, sa5_other_reasons | units.PATIENT_PERCEPTIBLE |
| `sa6_fractional` | protocol 9; D-009 | Fractional FAERS attribution | sa6_fractional_attribution | not computable |
| `sa7_serious_consumer` | protocol 9 | Serious-only; consumer-only | sa7_serious, sa7_consumer | analysis.SCOPE_VARIANTS |
| `sa8_mgps_prr` | protocol 9; ADR 0002; D-020 | MGPS EB05 >= 2 (N >= 3); PRR | sa8_mgps, sa8_prr | bq_steps.run_mgps; mgps.fit; disproportionality.prr_signal |
| `sa9_sham_dates` | protocol 9 | Sham index dates | sa9_sham_dates | units.build_sham_units; run.sham_comparison |
| `sa10_arima_options` | protocol 9 | ARIMA_PLUS without cleaning | sa10_arima_no_cleaning | arima.model_sql(sa10=True) |
| `sa11_dedup` | D-012 | latest_version_dedup vs api_equivalent for the bulk series; unit-level and conclusion changes for affected events and controls | sa11_dedup_counting, sa12_per_name | analysis.unit_level_changes |
| `sa12_per_name` | D-015 | Per-name vs firm-level attribution; unit-level and conclusion changes | sa12_per_name | analysis.unit_level_changes |
| `sa13_s5_drug_quality_letters_oai` | owner R-045; D-025 | S5 and the composite with only drug-quality (CGMP) warning letters and OAI inspections; conclusion changes | sa13_s5_drug_quality_letters_oai | analysis.s5_result, analysis.in_s5_scope, analysis.conclusion_changes |
| `sa14_resolved_event_firms` | owner R-045; D-025 | Primary restricted to matched sets whose event firm is resolved for S5; conclusion changes | sa14_resolved_event_firms | units.subset_filter, analysis.conclusion_changes |

## Analysis specs

Each spec changes only the fields its protocol row names; everything else equals the primary.

| Spec | Required by | Change from primary |
|---|---|---|
| `primary` | protocol 6-8 | Primary analysis |
| `recall_set_current` | D-017; owner R-019.1 | Current-directory recall set (377 events) (`recall_set='current'`) |
| `without_37_too_long_ingredient_events` | D-015; owner R-022.1 | Primary without matched sets of the 37 events in too-long FAERS ingredients (`subset='without_too_long_ingredients'`) |
| `without_22_directly_affected_events` | D-015; owner R-022.1 | Primary without matched sets of the 22 events with a too-long series of their own (`subset='without_too_long_series'`) |
| `sa1_s1_p095` | protocol 9 SA1 | S1 anomaly probability 0.95 (`s1_threshold=0.95`) |
| `sa1_s1_p0999` | protocol 9 SA1 | S1 anomaly probability 0.999 (`s1_threshold=0.999`) |
| `sa1_s2_mgps_eb05_1.5` | protocol 9 SA1; R-027.3 | S2 as MGPS, EB05 >= 1.5 and N >= 3 (`s2_method='mgps'`, `s2_mgps_threshold=1.5`) |
| `sa1_s2_mgps_eb05_3` | protocol 9 SA1; R-027.3 | S2 as MGPS, EB05 >= 3 and N >= 3 (`s2_method='mgps'`, `s2_mgps_threshold=3.0`) |
| `sa1_s3_arl52` | protocol 9 SA1 | S3 in-control ARL 52 weeks (`s3_arl=52.0`) |
| `sa1_s3_arl208` | protocol 9 SA1 | S3 in-control ARL 208 weeks (`s3_arl=208.0`) |
| `sa1_s4_2sd` | protocol 9 SA1 | S4 fall > 2 SD (`s4_sd=2.0`) |
| `sa1_s4_4sd` | protocol 9 SA1 | S4 fall > 4 SD (`s4_sd=4.0`) |
| `sa2_w26` | protocol 9 SA2 | W = 26 weeks (B unchanged) (`windows=Windows(baseline=(-104, -53), detection=(-26, -1))`) |
| `sa2_w104` | protocol 9 SA2 | W = 104 weeks, B = weeks -156..-105 (`windows=Windows(baseline=(-156, -105), detection=(-104, -1))`) |
| `sa3_publicity_excluded` | protocol 9 SA3; owner R-044.2 | Exclude matched sets with ingredient-wide FAERS surge (a), an FDA drug safety communication naming the ingredient in W (b; partial, no press announcements), or a nitrosamine recall reason (c) (`subset='without_publicity'`) |
| `sa4_report_date` | protocol 9 SA4 | Index date = first enforcement report date (`index_date='report_date'`) |
| `sa5_patient_perceptible` | protocol 9 SA5 | Events whose primary recall reason is patient-perceptible (`subset='patient_perceptible'`) |
| `sa5_other_reasons` | protocol 9 SA5 | Events with other primary recall reasons (`subset='other_reasons'`) |
| `sa7_serious` | protocol 9 SA7 | FAERS serious reports only (`report_scope='serious'`) |
| `sa7_consumer` | protocol 9 SA7 | FAERS consumer-reported only (`report_scope='consumer'`) |
| `sa8_mgps` | protocol 9 SA8 | S2 as MGPS, EB05 >= 2 and N >= 3 (`s2_method='mgps'`) |
| `sa8_prr` | protocol 9 SA8 | S2 as PRR >= 2, a >= 3, chi-squared >= 4 (`s2_method='prr'`) |
| `sa9_sham_dates` | protocol 9 SA9 | Events re-analyzed at placebo index dates (`sham=True`) |
| `sa10_arima_no_cleaning` | protocol 9 SA10 | ARIMA_PLUS without spike cleaning and step-change adjustment (`s1_clean=False`) |
| `sa11_dedup_counting` | D-012 | Per-name attribution with latest-version dedup counts for the bulk series (compared with sa12_per_name) (`attribution='name_unique'`, `counting='latest_version_dedup'`) |
| `sa12_per_name` | D-015 | Per-name FAERS attribution (`attribution='name_unique'`) |
| `sa13_s5_drug_quality_letters_oai` | owner R-045; D-025 | S5 counts only the 638 in-scope drug-quality (CGMP) warning letters and OAI inspections (no import alerts, no other letters) (`s5_scope='drug_quality_letters_oai'`) |
| `sa14_resolved_event_firms` | owner R-045; D-025 | Primary restricted to matched sets whose event firm is resolved for S5 (`subset='resolved_event_firm'`) |

Not computable: `sa6_fractional_attribution`: Not computable with aggregate FAERS access (D-009).

## Signals reported in every analysis

`Any` (composite S1–S5, the primary), `S1`–`S5`, `S3b` (exploratory), `S5_no_inspections` and
`Any_no_inspections` (required, D-016). Multiplicity: Holm over the five S1–S5 permutation
p-values in the primary; the composite is the single primary test; every sensitivity analysis
and S3b are exploratory and unadjusted (protocol Section 8).
