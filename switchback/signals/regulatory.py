"""S5: regulatory action against the firm in W (protocol Section 6; D-016).

Actions: a warning letter issued, an import-alert addition, or an inspection classified Official
Action Indicated (drug). Any action dated in weeks -52..-1 fires. D-016 makes "S5 without
inspections" a required analysis (inspection dates are end dates, which can look earlier than
the decision), so ``include_inspections`` switches them off.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

from switchback.signals.windows import DETECTION, in_window

ACTION_TYPES = ("warning_letter", "import_alert", "inspection_oai")


@dataclass(frozen=True)
class Action:
    """One public regulatory action against the event's firm."""

    action_type: str
    action_date: dt.date


def first_action(
    actions: list[Action], t0: dt.date, include_inspections: bool = True
) -> dt.date | None:
    """Date of the earliest qualifying action in W, or None."""
    dates = [
        a.action_date
        for a in actions
        if a.action_type in ACTION_TYPES
        and (include_inspections or a.action_type != "inspection_oai")
        and in_window(a.action_date, t0, DETECTION)
    ]
    return min(dates) if dates else None
