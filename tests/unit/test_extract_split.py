"""Seeded, year-stratified dev/test split (switchback.extract.split)."""

from __future__ import annotations

from switchback.extract.split import split


def letters(n_per_year: dict[str, int]) -> list[dict[str, str]]:
    return [
        {"letter_url": f"u{year}-{i}", "letter_issue_date": f"{year}-01-01"}
        for year, n in n_per_year.items()
        for i in range(n)
    ]


def test_split_is_stratified_and_deterministic() -> None:
    data = letters({"2021": 10, "2022": 25})
    first, second = split(data), split(list(reversed(data)))
    assert first == second
    dev = [u for u, part in first.items() if part == "dev"]
    assert sum(u.startswith("u2021") for u in dev) == 2
    assert sum(u.startswith("u2022") for u in dev) == 5
    assert set(first.values()) == {"dev", "test"}
