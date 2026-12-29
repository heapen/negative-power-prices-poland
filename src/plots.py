"""Step 4: nine plots. Every function gets data and returns a figure,
so the same code is used for the PNG files and for the Streamlit app."""
import logging

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
from matplotlib.figure import Figure

from src.analysis import STRATEGIES, correlation_matrix, yearly_costs
from src.config import PLOTS_DIR, SLOT_HOURS
from src.database import (QUERY_ALL, QUERY_HOURLY_PRICES, QUERY_MONTHLY,
                          run_query)

logger = logging.getLogger(__name__)

BLUE, ORANGE, GREEN, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
GREY = "#b5b5b5"
SEASON_COLORS = {"Winter": BLUE, "Spring": GREEN,
                 "Summer": ORANGE, "Autumn": YELLOW}
STRATEGY_COLORS = dict(zip(STRATEGIES, [GREY, BLUE, YELLOW, GREEN]))
DAY_TYPES = ["Workday", "Weekend", "Holiday"]
MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
               "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
SCATTER_SAMPLE = 4000

sns.set_theme(style="whitegrid", rc={"grid.color": "#e7e7e7",
                                     "axes.edgecolor": "#c2c2c2"})


def plot_price_distribution(df: pd.DataFrame) -> Figure:
    """Plot 1 - distribution of the price."""
    # A few extreme values would make the rest of the histogram unreadable
    visible = df[df["price"].between(-500, 1500)]
    hidden = len(df) - len(visible)

    fig, ax = plt.subplots(figsize=(8, 4.5))
    sns.histplot(data=visible, x="price", binrange=(-500, 1500), binwidth=50,
                 color=BLUE, ax=ax)
    for bar in ax.patches:
        if bar.get_x() < 0:
            bar.set_facecolor(ORANGE)
    ax.axvline(0, color="black", linewidth=1)
    ax.set_title("Distribution of the price (orange = below zero)")
    ax.set_xlabel(f"Price (PLN/MWh), {hidden} extreme values not shown")
    ax.set_ylabel("Number of 15-minute slots")
    fig.tight_layout()
    return fig


def plot_hourly_profile(df: pd.DataFrame) -> Figure:
    """Plot 2 - average price during the day in every season."""
    data = df.groupby(["season", "hour"], as_index=False)["price"].mean()

    fig, ax = plt.subplots(figsize=(8, 4.5))
    sns.lineplot(data=data, x="hour", y="price", hue="season",
                 hue_order=[s for s in SEASON_COLORS if s in set(data["season"])],
                 palette=SEASON_COLORS, linewidth=2, ax=ax)
    ax.set_title("Average price during the day")
    ax.set_xlabel("Hour")
    ax.set_ylabel("Price (PLN/MWh)")
    ax.set_xticks(range(0, 24, 3))
    ax.legend(title="")
    fig.tight_layout()
    return fig


def plot_negative_heatmap(df: pd.DataFrame) -> Figure:
    """Plot 3 - how often the price is negative (month x hour)."""
    data = df.assign(negative=(df["price"] < 0) * 100)
    table = data.pivot_table(index="month", columns="hour", values="negative")
    table.index = [MONTH_NAMES[month - 1] for month in table.index]

    fig, ax = plt.subplots(figsize=(8, 4.5))
    sns.heatmap(table, cmap="Oranges", vmin=0, linewidths=0.5, ax=ax,
                cbar_kws={"label": "% of time below zero"})
    ax.set_title("When is the price negative?")
    ax.set_xlabel("Hour")
    ax.set_ylabel("")
    ax.tick_params(axis="y", rotation=0)
    fig.tight_layout()
    return fig


def plot_negative_hours(df: pd.DataFrame) -> Figure:
    """Plot 4 - number of negative hours in every month and year."""
    data = df.assign(hours=(df["price"] < 0) * SLOT_HOURS)
    data = data.groupby(["year", "month"], as_index=False)["hours"].sum()
    colors = {2024: GREY, 2025: BLUE, 2026: ORANGE}

    fig, ax = plt.subplots(figsize=(8, 4.5))
    sns.barplot(data=data, x="month", y="hours", hue="year", palette=colors,
                order=range(1, 13), ax=ax)
    ax.set_title("Hours with a negative price")
    ax.set_xlabel("")
    ax.set_ylabel("Hours in the month")
    ax.set_xticks(range(12), MONTH_NAMES)
    ax.legend(title="")
    fig.tight_layout()
    return fig


def plot_curtailment_trend(monthly: pd.DataFrame) -> Figure:
    """Plot 5 - trend: green energy switched off by the grid operator."""
    data = monthly.dropna()
    labels = [f"{MONTH_NAMES[month - 1]}\n{year}" if month in (1, 7) else
              MONTH_NAMES[month - 1][0]
              for year, month in zip(data["year"], data["month"])]
    x = range(len(data))

    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.bar(x, data["solar_lost_gwh"], color=YELLOW, label="Solar")
    ax.bar(x, data["wind_lost_gwh"], bottom=data["solar_lost_gwh"],
           color=BLUE, label="Wind")
    ax.set_title("Green energy switched off by the grid operator")
    ax.set_ylabel("GWh per month")
    ax.set_xticks(x, labels)
    ax.grid(axis="x", visible=False)
    ax.legend()
    fig.tight_layout()
    return fig


def plot_day_types(df: pd.DataFrame) -> Figure:
    """Plot 6 - categorical: price on workdays, weekends and holidays."""
    order = [name for name in DAY_TYPES if name in set(df["day_type"])]

    fig, ax = plt.subplots(figsize=(8, 4.5))
    # Outliers are hidden because thousands of points cover the picture
    sns.boxplot(data=df, x="day_type", y="price", order=order, color="#84b9f3",
                width=0.5, showfliers=False, ax=ax)
    ax.axhline(0, color=ORANGE, linewidth=1.5)
    ax.set_title("Price by type of day")
    ax.set_xlabel("")
    ax.set_ylabel("Price (PLN/MWh)")
    fig.tight_layout()
    return fig


def plot_renewables_vs_price(df: pd.DataFrame) -> Figure:
    """Plot 7 - relation between the share of sun and wind and the price."""
    data = df.sample(min(SCATTER_SAMPLE, len(df)), random_state=1)

    fig, ax = plt.subplots(figsize=(8, 4.5))
    sns.scatterplot(data=data, x="renewable_share", y="price", s=12,
                    alpha=0.35, color=BLUE, linewidth=0, ax=ax)
    ax.axhline(0, color=ORANGE, linewidth=1.5)
    ax.set_ylim(-600, 1600)
    ax.set_title(f"More sun and wind, lower price ({len(data)} random slots)")
    ax.set_xlabel("Solar + wind generation as % of demand")
    ax.set_ylabel("Price (PLN/MWh)")
    fig.tight_layout()
    return fig


def plot_correlation(df: pd.DataFrame) -> Figure:
    """Plot 8 - correlation matrix calculated with NumPy."""
    fig, ax = plt.subplots(figsize=(7, 5))
    sns.heatmap(correlation_matrix(df), annot=True, fmt=".2f", cmap="RdBu_r",
                vmin=-1, vmax=1, square=True, linewidths=0.5, ax=ax)
    ax.set_title("Correlation matrix")
    fig.tight_layout()
    return fig


def plot_strategies(costs: pd.DataFrame) -> Figure:
    """Plot 9 - yearly cost of the strategies, usual hour = 100%."""
    data = costs.div(costs["Usual hour"], axis=0) * 100
    data = data.reset_index(names="appliance").melt(
        id_vars="appliance", var_name="strategy", value_name="pct")

    fig, ax = plt.subplots(figsize=(8, 4.5))
    sns.barplot(data=data, x="appliance", y="pct", hue="strategy",
                palette=STRATEGY_COLORS, ax=ax)
    for container in ax.containers:
        ax.bar_label(container, fmt="%.0f", padding=2, fontsize=9)
    ax.set_title("Cost of energy compared with the usual hour (= 100%)")
    ax.set_xlabel("")
    ax.set_ylabel("% of the usual cost")
    ax.set_ylim(0, 125)
    ax.legend(title="", ncol=4, loc="upper center", fontsize=9)
    fig.tight_layout()
    return fig


def save_all_plots() -> None:
    """Draw all plots for the full data and save them as PNG files."""
    PLOTS_DIR.mkdir(exist_ok=True)
    df = run_query(QUERY_ALL)
    costs = yearly_costs(run_query(QUERY_HOURLY_PRICES))

    figures = {
        "1_price_distribution": plot_price_distribution(df),
        "2_hourly_profile": plot_hourly_profile(df),
        "3_negative_heatmap": plot_negative_heatmap(df),
        "4_negative_hours": plot_negative_hours(df),
        "5_curtailment_trend": plot_curtailment_trend(run_query(QUERY_MONTHLY)),
        "6_day_types": plot_day_types(df),
        "7_renewables_vs_price": plot_renewables_vs_price(df),
        "8_correlation": plot_correlation(df),
        "9_strategies": plot_strategies(costs),
    }
    for name, fig in figures.items():
        fig.savefig(PLOTS_DIR / f"{name}.png", dpi=120)
        plt.close(fig)
    logger.info("%d plots saved in %s", len(figures), PLOTS_DIR.name)
