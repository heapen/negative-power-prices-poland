"""Tests of the business rules. Run: python -m pytest"""
import pytest

from src.logic import (classify_price, energy_cost, find_cheapest_start,
                       get_day_type, longest_negative_streak,
                       negative_price_risk, window_price)


@pytest.mark.parametrize("price, expected", [
    (-0.01, "Negative"), (0, "Cheap"), (299.99, "Cheap"),
    (300, "Normal"), (600, "Expensive"),
])
def test_classify_price_limits(price, expected):
    assert classify_price(price) == expected


def test_holiday_is_more_important_than_weekend():
    assert get_day_type(6, True) == "Holiday"
    assert get_day_type(5, False) == "Weekend"
    assert get_day_type(4, False) == "Workday"


def test_risk_needs_sun_and_a_free_day():
    assert negative_price_risk(5, 12, "Weekend") == "High"
    assert negative_price_risk(5, 12, "Workday") == "Medium"
    assert negative_price_risk(5, 20, "Weekend") == "Low"
    assert negative_price_risk(12, 12, "Holiday") == "Low"


def test_longest_streak_is_in_hours():
    # Streaks of 1 and 3 slots, 3 * 15 minutes = 0.75 h
    assert longest_negative_streak([5, -1, 5, -1, -2, -3, 0]) == 0.75
    assert longest_negative_streak([]) == 0


def test_cheapest_window():
    prices = [100, 50, -10, -20, 80]
    assert find_cheapest_start(prices, 2) == 2
    assert window_price(prices, 2, 2) == -15


@pytest.mark.parametrize("duration", [0, 6])
def test_wrong_duration_is_rejected(duration):
    with pytest.raises(ValueError):
        find_cheapest_start([1, 2, 3, 4, 5], duration)


def test_window_after_midnight_is_rejected():
    with pytest.raises(ValueError):
        window_price([1, 2, 3], 2, 2)


def test_energy_cost_with_vat():
    assert energy_cost(10, 500) == pytest.approx(6.15)
