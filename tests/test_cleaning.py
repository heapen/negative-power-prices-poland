"""Tests of the data cleaning, mostly the time zones and missing values."""
import pandas as pd
import pytest

from src.cleaning import (build_days, check_tables, clean_curtailment,
                          clean_grid, clean_prices)


def make_prices(times: list[str]) -> pd.DataFrame:
    return pd.DataFrame({"dtime_utc": times, "rce_pln": 100.0})


def test_slot_end_is_changed_to_local_start():
    # 22:15 UTC is the end of the first slot of 1 July in Poland (UTC+2)
    result = clean_prices(make_prices(["2024-06-30 22:15"]))
    assert result.iloc[0]["date"] == "2024-07-01"
    assert result.iloc[0]["hour"] == 0


def test_october_clock_change_keeps_both_hours():
    # Local 02:00-02:15 happens twice, but in UTC these are two times
    result = clean_prices(make_prices(["2025-10-26 00:15", "2025-10-26 01:15"]))
    assert result["hour"].tolist() == [2, 2]
    assert result["time_utc"].is_unique


def test_duplicates_are_removed():
    result = clean_prices(make_prices(["2025-01-01 10:15"] * 2))
    assert len(result) == 1


def test_curtailment_zero_and_no_data_are_different():
    times = ["2025-05-01 10:15", "2025-05-01 10:30"]
    raw_grid = pd.DataFrame({"dtime_utc": times, "demand": 200.0,
                             "pv": 50.0, "wi": 50.0})
    raw_curtailment = pd.DataFrame({
        "dtime_utc": times[1:], "pv_red_balance": [-30.0],
        "pv_red_network": [-5.0], "wi_red_balance": [None],
        "wi_red_network": [None]})

    assert clean_curtailment(raw_curtailment).iloc[0, 1] == 35
    grid = clean_grid(raw_grid, raw_curtailment)
    assert pd.isna(grid.iloc[0]["solar_curtailed_mw"])   # outside the report
    assert grid.iloc[1]["wind_curtailed_mw"] == 0        # empty in the report
    assert grid.iloc[0]["renewable_share"] == 50


def test_calendar():
    days = build_days(pd.Series(["2026-04-06", "2026-04-07", "2026-04-11"]))
    assert days["day_type"].tolist() == ["Holiday", "Workday", "Weekend"]


def test_gap_in_data_stops_the_pipeline():
    prices = clean_prices(make_prices(["2025-01-01 10:15", "2025-01-01 11:15"]))
    with pytest.raises(ValueError, match="gaps"):
        check_tables(prices, prices)
