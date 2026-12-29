"""Step 2: clean the raw reports and split them into three tables."""
import logging

import numpy as np
import pandas as pd

from src.config import (CLEAN_DIR, FIXED_HOLIDAYS, OTHER_HOLIDAYS, RAW_DIR,
                        TIMEZONE)
from src.logic import get_day_type, get_season

logger = logging.getLogger(__name__)

GRID_COLUMNS = {"demand": "demand_mw", "pv": "solar_mw", "wi": "wind_mw"}
SOLAR_CURTAILMENT = ["pv_red_balance", "pv_red_network"]
WIND_CURTAILMENT = ["wi_red_balance", "wi_red_network"]


def add_time_utc(df: pd.DataFrame) -> pd.DataFrame:
    """Add the START of every 15-minute slot in UTC and remove duplicates.

    PSE gives the END of the slot, so 00:15 means 00:00-00:15.
    I use UTC as the key because in local time one hour is missing in March
    and one hour appears twice in October.
    """
    df = df.copy()
    slot_end = pd.to_datetime(df["dtime_utc"], utc=True)
    df["time_utc"] = slot_end - pd.Timedelta(minutes=15)
    return df.drop_duplicates(subset="time_utc").sort_values("time_utc")


def clean_prices(raw: pd.DataFrame) -> pd.DataFrame:
    """Return the price table with the local date and hour."""
    df = add_time_utc(raw)
    local_time = df["time_utc"].dt.tz_convert(TIMEZONE)
    df["date"] = local_time.dt.strftime("%Y-%m-%d")
    df["hour"] = local_time.dt.hour
    df["price"] = pd.to_numeric(df["rce_pln"], errors="coerce")
    df = df.dropna(subset=["price"])
    return df[["time_utc", "date", "hour", "price"]]


def clean_curtailment(raw: pd.DataFrame) -> pd.DataFrame:
    """Return the solar and wind power switched off by the grid operator.

    An empty cell inside the report means that nothing was switched off,
    so it becomes 0. The raw values are negative, so I change the sign.
    """
    df = add_time_utc(raw)
    df["solar_curtailed_mw"] = df[SOLAR_CURTAILMENT].fillna(0).sum(axis=1).abs()
    df["wind_curtailed_mw"] = df[WIND_CURTAILMENT].fillna(0).sum(axis=1).abs()
    return df[["time_utc", "solar_curtailed_mw", "wind_curtailed_mw"]]


def clean_grid(raw_grid: pd.DataFrame,
               raw_curtailment: pd.DataFrame) -> pd.DataFrame:
    """Join demand and generation with curtailment."""
    grid = add_time_utc(raw_grid).rename(columns=GRID_COLUMNS)
    grid = grid[["time_utc"] + list(GRID_COLUMNS.values())]

    # The curtailment report starts on 24 September 2024. After the left join
    # the earlier rows stay empty: here "no data" is not the same as 0.
    grid = grid.merge(clean_curtailment(raw_curtailment), on="time_utc",
                      how="left", validate="one_to_one")

    renewables = grid["solar_mw"] + grid["wind_mw"]
    grid["renewable_share"] = np.where(
        grid["demand_mw"] > 0, renewables / grid["demand_mw"] * 100, np.nan)
    grid["renewable_share"] = grid["renewable_share"].round(2)
    return grid


def build_days(dates: pd.Series) -> pd.DataFrame:
    """Build the calendar table: one row for every day."""
    days = pd.DataFrame({"date": sorted(dates.unique())})
    parsed = pd.to_datetime(days["date"])
    days["year"] = parsed.dt.year
    days["month"] = parsed.dt.month
    days["weekday"] = parsed.dt.day_of_week
    days["season"] = days["month"].apply(get_season)

    is_holiday = (days["date"].str[5:].isin(FIXED_HOLIDAYS)
                  | days["date"].isin(OTHER_HOLIDAYS))
    days["day_type"] = [get_day_type(weekday, holiday) for weekday, holiday
                        in zip(days["weekday"], is_holiday)]
    return days


def check_tables(prices: pd.DataFrame, grid: pd.DataFrame) -> None:
    """Stop the pipeline if the cleaned data is not complete."""
    gaps = prices["time_utc"].diff().dropna() != pd.Timedelta(minutes=15)
    if gaps.any():
        raise ValueError(f"Price data has {gaps.sum()} gaps")
    if set(prices["time_utc"]) != set(grid["time_utc"]):
        raise ValueError("Price and grid data cover different time slots")


def clean_all() -> None:
    """Read the raw files, clean them and save three CSV tables."""
    missing = [name for name in ("prices.csv", "grid.csv", "curtailment.csv")
               if not (RAW_DIR / name).exists()]
    if missing:
        raise FileNotFoundError(
            f"Missing raw files: {missing}. Run: python pipeline.py download")

    raw_prices = pd.read_csv(RAW_DIR / "prices.csv")
    raw_grid = pd.read_csv(RAW_DIR / "grid.csv")
    raw_curtailment = pd.read_csv(RAW_DIR / "curtailment.csv")

    prices = clean_prices(raw_prices)
    grid = clean_grid(raw_grid, raw_curtailment)
    days = build_days(prices["date"])
    check_tables(prices, grid)

    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    for name, table in {"days": days, "prices": prices, "grid": grid}.items():
        if "time_utc" in table:
            table = table.assign(
                time_utc=table["time_utc"].dt.strftime("%Y-%m-%d %H:%M"))
        table.to_csv(CLEAN_DIR / f"{name}.csv", index=False)
        logger.info("%s: %d rows, %d missing values", name, len(table),
                    table.isna().sum().sum())
