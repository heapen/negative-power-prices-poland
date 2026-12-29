"""Matrix operations and the comparison of household strategies."""
import numpy as np
import pandas as pd

from src.config import SLOT_HOURS, VAT
from src.logic import (APPLIANCES, Appliance, energy_cost,
                       find_cheapest_start, negative_price_risk, window_price)

CORRELATION_COLUMNS = ["price", "demand_mw", "solar_mw", "wind_mw",
                       "renewable_share"]
NIGHT_START = 1
NOON_START = 12
STRATEGIES = ["Usual hour", "Night (01:00)", "Noon (12:00)", "Cheapest hours"]


# ---------- Matrix operations ----------

def correlation_matrix(df: pd.DataFrame) -> pd.DataFrame:
    """Calculate the correlation matrix by hand: R = Z^T @ Z / n."""
    values = df[CORRELATION_COLUMNS].to_numpy(dtype=float)
    std = values.std(axis=0)
    if len(values) < 2 or (std == 0).any():
        raise ValueError("Not enough different values for a correlation")
    z = (values - values.mean(axis=0)) / std
    result = z.T @ z / len(z)
    return pd.DataFrame(result, index=CORRELATION_COLUMNS,
                        columns=CORRELATION_COLUMNS)


def usage_matrix(appliances: list[Appliance]) -> np.ndarray:
    """Return kWh used in every hour: one row per appliance, 24 columns."""
    usage = np.zeros((len(appliances), 24))
    for row, item in enumerate(appliances):
        end = item.usual_start + item.duration_hours
        usage[row, item.usual_start:end] = item.energy_kwh / item.duration_hours
    return usage


def monthly_cycle_cost(hourly: pd.DataFrame) -> pd.DataFrame:
    """Cost of one cycle at the usual hour in every month (PLN).

    Matrix product: (appliances x 24 hours) @ (24 hours x months).
    """
    data = hourly.assign(month=hourly["date"].str[:7])
    prices = data.pivot_table(index="hour", columns="month", values="price")
    usage = usage_matrix(APPLIANCES)
    # kWh * PLN/MWh, so I divide by 1000 and add VAT
    costs = usage @ prices.to_numpy() / 1000 * (1 + VAT)
    return pd.DataFrame(costs, index=[a.name for a in APPLIANCES],
                        columns=prices.columns)


# ---------- Household strategies ----------

def compare_strategies(hourly: pd.DataFrame,
                       appliance: Appliance) -> pd.DataFrame:
    """Cost of one cycle on every day for four different strategies.

    PSE publishes the prices one day earlier, so also "Cheapest hours"
    uses only information that a household really has.
    """
    rows = []
    for date, day in hourly.groupby("date"):
        hours = day["hour"].tolist()
        prices = day["price"].tolist()
        # .index() is needed because the March clock change day has 23 hours
        starts = [
            hours.index(appliance.usual_start),
            hours.index(NIGHT_START),
            hours.index(NOON_START),
            find_cheapest_start(prices, appliance.duration_hours),
        ]
        row = {"date": date}
        for strategy, start in zip(STRATEGIES, starts):
            price = window_price(prices, start, appliance.duration_hours)
            row[strategy] = energy_cost(appliance.energy_kwh, price)
        rows.append(row)
    return pd.DataFrame(rows).set_index("date")


def yearly_costs(hourly: pd.DataFrame) -> pd.DataFrame:
    """Average cost per year (PLN) of every appliance and strategy."""
    result = {}
    for item in APPLIANCES:
        average = compare_strategies(hourly, item).mean()
        result[item.name] = average * item.uses_per_week * 52
    return pd.DataFrame(result).T


# ---------- Check of the calendar rule ----------

def check_risk_rule(df: pd.DataFrame) -> pd.DataFrame:
    """Show how often the price was really negative in every risk group."""
    risk = [negative_price_risk(month, hour, day_type) for month, hour, day_type
            in zip(df["month"], df["hour"], df["day_type"])]
    data = pd.DataFrame({"risk": risk, "negative": df["price"].to_numpy() < 0})

    table = data.groupby("risk")["negative"].agg(["size", "sum", "mean"])
    table = table.reindex(["Low", "Medium", "High"]).dropna()
    return pd.DataFrame({
        "hours": table["size"] * SLOT_HOURS,
        "negative_hours": table["sum"] * SLOT_HOURS,
        "negative_pct": (table["mean"] * 100).round(1),
    })
