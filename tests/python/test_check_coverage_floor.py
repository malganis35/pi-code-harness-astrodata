"""Tests for the coverage ratchet: the floor may only go up."""

from __future__ import annotations

import check_coverage_floor as cf
import pytest


def test_same_or_higher_floor_is_ok() -> None:
    assert cf.compare({"python": 80, "typescript": 0}, {"python": 80, "typescript": 0}) == []
    assert cf.compare({"python": 90, "typescript": 10}, {"python": 80, "typescript": 0}) == []


def test_lower_floor_is_rejected() -> None:
    problems = cf.compare({"python": 70, "typescript": 0}, {"python": 80, "typescript": 0})
    assert len(problems) == 1
    assert "python" in problems[0]


def test_removed_key_is_rejected() -> None:
    assert cf.compare({"python": 80}, {"python": 80, "typescript": 5}) != []


def test_new_key_is_allowed() -> None:
    assert cf.compare({"python": 80, "typescript": 5}, {"python": 80}) == []


@pytest.mark.parametrize(
    "bad", [{"python": "80"}, {"python": -1}, {"python": 101}, {"python": True}]
)
def test_invalid_values_are_rejected(bad: dict[str, object]) -> None:
    assert cf.validate(bad) != []


def test_valid_values_pass() -> None:
    assert cf.validate({"python": 0, "typescript": 100.0}) == []
