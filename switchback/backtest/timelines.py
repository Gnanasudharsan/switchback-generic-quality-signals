"""Per-event timeline charts (protocol Section 7.6) as small standalone SVG files.

Each chart shows, for one event's firm and product, weekly firm-level FAERS report counts from
week -104 to +12, the weeks or dates where S1-S5 fired in W, regulatory actions against the firm
(warning letters, import-alert additions, OAI inspections), the SDUD market share by quarter,
and the index date t0. Text is factual; the caption states that a signal is for review and that
FAERS reports do not establish causation.
"""

from __future__ import annotations

import datetime as dt
from html import escape
from typing import Any

from switchback.backtest.outcomes import SignalResult

WIDTH, HEIGHT = 760, 300
LEFT, RIGHT, TOP = 50, 20, 36
FAERS_HEIGHT, SHARE_TOP, SHARE_HEIGHT = 110, 196, 50
FIRST_WEEK, LAST_WEEK = -104, 12
SIGNAL_ROWS = ("S1", "S2", "S3", "S4", "S5")
INK, MUTED, ACCENT, GRID = "#1f2937", "#6b7280", "#b45309", "#e5e7eb"


def _x(week: float) -> float:
    span = LAST_WEEK - FIRST_WEEK + 1
    return LEFT + (week - FIRST_WEEK) / span * (WIDTH - LEFT - RIGHT)


def _week_of(day: dt.date, t0: dt.date) -> float:
    return (day - t0).days / 7


def render(
    event: dict[str, Any],
    t0: dt.date,
    faers: dict[int, int],
    shares: dict[int, float],
    signals: dict[str, SignalResult],
    actions: list[dict[str, Any]],
) -> str:
    """SVG text for one event."""
    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" '
        f'viewBox="0 0 {WIDTH} {HEIGHT}" font-family="sans-serif" font-size="10">',
        f'<rect width="{WIDTH}" height="{HEIGHT}" fill="white"/>',
        f'<text x="{LEFT}" y="14" font-size="12" fill="{INK}">'
        f"{escape(event.get('ingredient_name', ''))} ({escape(event.get('family', ''))}), "
        f"{escape(event.get('firm_name', ''))}: recall initiated {t0.isoformat()}</text>",
        f'<text x="{LEFT}" y="27" fill="{MUTED}">Signals are for review, not evidence of a '
        f"quality defect. FAERS reports do not establish causation.</text>",
    ]
    base = TOP + FAERS_HEIGHT
    # Windows: shade W, mark t0.
    parts.append(
        f'<rect x="{_x(-52):.1f}" y="{TOP}" width="{_x(0) - _x(-52):.1f}" '
        f'height="{FAERS_HEIGHT}" fill="#fef3c7"/>'
    )
    peak = max([faers.get(w, 0) for w in range(FIRST_WEEK, LAST_WEEK + 1)] + [1])
    bar = (_x(1) - _x(0)) * 0.8
    for week in range(FIRST_WEEK, LAST_WEEK + 1):
        value = faers.get(week, 0)
        if value:
            height = value / peak * (FAERS_HEIGHT - 6)
            parts.append(
                f'<rect x="{_x(week):.1f}" y="{base - height:.1f}" width="{bar:.1f}" '
                f'height="{height:.1f}" fill="{MUTED}"/>'
            )
    parts.append(f'<line x1="{LEFT}" y1="{base}" x2="{WIDTH - RIGHT}" y2="{base}" stroke="{INK}"/>')
    parts.append(
        f'<text x="4" y="{TOP + 10}" fill="{MUTED}">FAERS/wk</text>'
        f'<text x="4" y="{TOP + 22}" fill="{MUTED}">max {peak}</text>'
    )
    for week in (-104, -52, 0, 12):
        parts.append(
            f'<text x="{_x(week):.1f}" y="{base + 11}" text-anchor="middle" '
            f'fill="{MUTED}">{week}</text>'
        )
    # Signal rows.
    for row, name in enumerate(SIGNAL_ROWS):
        y = base + 22 + row * 8
        result = signals.get(name, SignalResult(None))
        label = {True: "fired", False: "no", None: "n/a"}[result.fired]
        parts.append(f'<text x="4" y="{y + 3}" fill="{MUTED}">{name} {label}</text>')
        if result.fired and result.first_date:
            parts.append(
                f'<circle cx="{_x(_week_of(result.first_date, t0)):.1f}" cy="{y}" '
                f'r="3" fill="{ACCENT}"/>'
            )
    # Regulatory actions.
    for action in actions:
        action_week = _week_of(action["action_date"], t0)
        if FIRST_WEEK <= action_week <= LAST_WEEK:
            parts.append(
                f'<line x1="{_x(action_week):.1f}" y1="{TOP}" x2="{_x(action_week):.1f}" '
                f'y2="{base}" stroke="#2563eb" stroke-dasharray="2,2"/>'
            )
    # SDUD share by quarter.
    share_base = SHARE_TOP + SHARE_HEIGHT + 30
    points = [(q * 13 + 6.5, s) for q, s in sorted(shares.items()) if -8 <= q <= 0]
    if points:
        top = max(s for _, s in points) or 1.0
        coords = " ".join(
            f"{_x(w):.1f},{share_base - s / top * SHARE_HEIGHT:.1f}" for w, s in points
        )
        parts.append(f'<polyline points="{coords}" fill="none" stroke="{INK}"/>')
        parts.append(
            f'<text x="4" y="{share_base - SHARE_HEIGHT + 8}" fill="{MUTED}">'
            f"SDUD share (max {top:.2f})</text>"
        )
    parts.append(
        f'<line x1="{_x(0):.1f}" y1="{TOP}" x2="{_x(0):.1f}" y2="{share_base}" stroke="{ACCENT}"/>'
    )
    parts.append(f'<text x="{_x(0) + 3:.1f}" y="{TOP + 10}" fill="{ACCENT}">t0</text>')
    parts.append(
        f'<text x="{LEFT}" y="{HEIGHT - 4}" fill="{MUTED}">Shaded: detection window W '
        f"(weeks -52..-1). Dashed: regulatory actions. Weeks relative to t0.</text>"
    )
    parts.append("</svg>")
    return "\n".join(parts)
