"""S1: BigQuery ML ARIMA_PLUS anomaly detection (protocol Section 6).

One model per (event or control) series, trained on window B only, then ``ML.DETECT_ANOMALIES``
on W passed as new data. Options are fixed by the protocol; SA10 turns off spike cleaning and
step-change adjustment. The signal fires when any W week has anomaly_probability >= threshold
(0.99 primary; 0.95 and 0.999 in SA1) and a count above upper_bound. This module only builds the
SQL; it is executed in Phase 5 (sandbox: CREATE OR REPLACE MODEL is allowed, DML is not).
"""

from __future__ import annotations

import re

IDENTIFIER = re.compile(r"^[A-Za-z0-9_.-]+$")


def _checked(name: str) -> str:
    """Only plain project.dataset.table names are interpolated into SQL."""
    if not IDENTIFIER.match(name):
        raise ValueError(f"not a plain BigQuery identifier: {name!r}")
    return name


def model_sql(
    model: str, training_table: str, sa10: bool = False, baseline: tuple[int, int] = (-104, -53)
) -> str:
    """CREATE OR REPLACE MODEL statement, trained on baseline weeks only."""
    clean = "FALSE" if sa10 else "TRUE"
    model, training_table = _checked(model), _checked(training_table)
    return f"""CREATE OR REPLACE MODEL `{model}`
OPTIONS (
  MODEL_TYPE = 'ARIMA_PLUS',
  TIME_SERIES_TIMESTAMP_COL = 'week_start',
  TIME_SERIES_DATA_COL = 'reports',
  TIME_SERIES_ID_COL = 'series_key',
  DATA_FREQUENCY = 'WEEKLY',
  CLEAN_SPIKES_AND_DIPS = {clean},
  ADJUST_STEP_CHANGES = {clean},
  DECOMPOSE_TIME_SERIES = TRUE
) AS
SELECT series_key, week_start, reports
FROM `{training_table}`
WHERE week BETWEEN {int(baseline[0])} AND {int(baseline[1])}"""


def detect_sql(
    model: str,
    detection_table: str,
    threshold: float = 0.99,
    detection: tuple[int, int] = (-52, -1),
) -> str:
    """Anomaly detection on W as new data; returns firing weeks per series."""
    model, detection_table = _checked(model), _checked(detection_table)
    threshold = float(threshold)
    return f"""SELECT series_key, week_start, reports, anomaly_probability, upper_bound
FROM ML.DETECT_ANOMALIES(
  MODEL `{model}`,
  STRUCT({threshold} AS anomaly_prob_threshold),
  (SELECT series_key, week_start, reports FROM `{detection_table}`
   WHERE week BETWEEN {int(detection[0])} AND {int(detection[1])}))
WHERE anomaly_probability >= {threshold} AND reports > upper_bound"""
