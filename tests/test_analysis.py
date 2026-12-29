"""Tests of the matrix operations and strategies."""
import numpy as np
import pandas as pd
import pytest

from src.analysis import (CORRELATION_COLUMNS, compare_strategies,
                          correlation_matrix, usage_matrix)
from src.logic import APPLIANCES


def test_correlation_is_the_same_as_numpy():
    values = np.random.default_rng(1).normal(size=(50, 5))
    df = pd.DataFrame(values, columns=CORRELATION_COLUMNS)
    expected = np.corrcoef(values, rowvar=False)
    assert np.allclose(correlation_matrix(df), expected)


def test_correlation_needs_different_values():
    df = pd.DataFrame(np.ones((5, 5)), columns=CORRELATION_COLUMNS)
    with pytest.raises(ValueError):
        correlation_matrix(df)


def test_usage_matrix_keeps_all_energy():
    usage = usage_matrix(APPLIANCES)
    assert usage.shape == (len(APPLIANCES), 24)
    assert np.allclose(usage.sum(axis=1), [a.energy_kwh for a in APPLIANCES])


def test_cheapest_strategy_works_on_a_23_hour_day():
    # In March the hour 2 does not exist
    hours = [hour for hour in range(24) if hour != 2]
    hourly = pd.DataFrame({"date": "2026-03-29", "hour": hours,
                           "price": [100 - hour for hour in hours]})
    costs = compare_strategies(hourly, APPLIANCES[0]).iloc[0]
    assert costs["Cheapest hours"] == costs.min()
