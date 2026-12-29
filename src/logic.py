"""Business rules of the project. Pure functions, no files and no database."""
from dataclasses import dataclass

from src.config import CHEAP_LIMIT, EXPENSIVE_LIMIT, SLOT_HOURS, VAT


@dataclass(frozen=True)
class Appliance:
    """A home appliance that can be started at a different hour."""
    name: str
    energy_kwh: float       # energy used in one cycle
    duration_hours: int
    usual_start: int        # hour when people normally start it
    uses_per_week: int


# Typical values, they are my assumptions and not a part of the PSE data
APPLIANCES = [
    Appliance("Washing machine", 1.0, 2, 18, 4),
    Appliance("Dishwasher", 1.2, 2, 20, 5),
    Appliance("Tumble dryer", 2.0, 2, 20, 3),
    Appliance("Electric car", 22.0, 6, 18, 2),
]


# ---------- Labels ----------

def get_season(month: int) -> str:
    """Return the season of a month."""
    if month in (12, 1, 2):
        return "Winter"
    elif month in (3, 4, 5):
        return "Spring"
    elif month in (6, 7, 8):
        return "Summer"
    else:
        return "Autumn"


def get_day_type(weekday: int, is_holiday: bool) -> str:
    """Return the type of a day (weekday: Monday = 0, Sunday = 6)."""
    if is_holiday:
        return "Holiday"
    elif weekday >= 5:
        return "Weekend"
    else:
        return "Workday"


def classify_price(price: float) -> str:
    """Put a price in PLN/MWh into one of four classes."""
    if price < 0:
        return "Negative"
    elif price < CHEAP_LIMIT:
        return "Cheap"
    elif price < EXPENSIVE_LIMIT:
        return "Normal"
    else:
        return "Expensive"


def negative_price_risk(month: int, hour: int, day_type: str) -> str:
    """Estimate the risk of a negative price using only the calendar.

    The rule is simple common sense: a lot of sun and low demand.
    analysis.check_risk_rule compares it with the real prices.
    """
    sunny_month = 3 <= month <= 9
    midday = 10 <= hour <= 15

    if not (sunny_month and midday):
        return "Low"
    elif day_type == "Workday":
        return "Medium"
    else:                       # a lot of sun and closed factories
        return "High"


# ---------- Calculations ----------

def longest_negative_streak(prices: list[float]) -> float:
    """Return the longest time in hours with prices below zero in a row."""
    longest = 0
    current = 0
    for price in prices:
        if price < 0:
            current += 1
            longest = max(longest, current)
        else:
            current = 0         # the streak is broken, count again
    return longest * SLOT_HOURS


def window_price(prices: list[float], start: int, duration: int) -> float:
    """Return the average price of `duration` hours beginning at `start`."""
    window = prices[start:start + duration]
    if start < 0 or len(window) < duration:
        raise ValueError("The cycle does not fit into the day")
    return sum(window) / duration


def find_cheapest_start(prices: list[float], duration: int) -> int:
    """Return the position of the cheapest window (sliding window)."""
    if duration < 1 or duration > len(prices):
        raise ValueError("Duration must be between 1 and the day length")

    best_start = 0
    best_price = window_price(prices, 0, duration)
    for start in range(1, len(prices) - duration + 1):
        price = window_price(prices, start, duration)
        if price < best_price:
            best_price = price
            best_start = start
    return best_start


def energy_cost(energy_kwh: float, price_mwh: float) -> float:
    """Return the cost in PLN with VAT. Prices are per MWh (1000 kWh)."""
    return energy_kwh * price_mwh / 1000 * (1 + VAT)
