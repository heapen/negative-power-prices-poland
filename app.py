"""Streamlit dashboard. Run: streamlit run app.py"""
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from src.analysis import check_risk_rule, yearly_costs
from src.config import CHEAP_LIMIT, DB_PATH, EXPENSIVE_LIMIT, SLOT_HOURS
from src.database import (QUERY_ALL, QUERY_DAY_TYPES, QUERY_EXTREME_DAYS,
                          QUERY_HOURLY_PRICES, QUERY_MONTHLY, create_database,
                          run_query)
from src.logic import (APPLIANCES, classify_price, energy_cost,
                       find_cheapest_start, longest_negative_streak,
                       negative_price_risk, window_price)
from src.plots import (BLUE, GREEN, ORANGE, plot_correlation,
                       plot_curtailment_trend, plot_day_types,
                       plot_hourly_profile, plot_negative_heatmap,
                       plot_negative_hours, plot_price_distribution,
                       plot_renewables_vs_price, plot_strategies)

st.set_page_config(page_title="Negative electricity prices", layout="wide")


# ---------- Loading data ----------

# Streamlit runs the whole script again after every click.
# cache_data remembers the result, so the database is read only once.
@st.cache_data
def load_data() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return the 15-minute data and the hourly prices."""
    # Streamlit Cloud has no project.db at the first start,
    # so the app builds it from the clean CSV files
    if not DB_PATH.exists():
        create_database()
    return run_query(QUERY_ALL), run_query(QUERY_HOURLY_PRICES)


@st.cache_data
def load_yearly_costs(hourly: pd.DataFrame) -> pd.DataFrame:
    return yearly_costs(hourly)


def show_plot(fig) -> None:
    """Show a figure and close it, so it does not stay in the memory."""
    st.pyplot(fig)
    plt.close(fig)


# ---------- Sidebar ----------

def filter_data(df: pd.DataFrame) -> pd.DataFrame:
    """Show the filters and return only the selected rows."""
    st.sidebar.header("Filters")
    first, last = pd.to_datetime(df["date"].iloc[[0, -1]]).dt.date
    dates = st.sidebar.date_input("Dates", (first, last),
                                  min_value=first, max_value=last)
    day_types = st.sidebar.multiselect("Type of day (empty = all)",
                                       ["Workday", "Weekend", "Holiday"])
    hour_from, hour_to = st.sidebar.slider("Hours", 0, 23, (0, 23))
    st.sidebar.caption("The filters change the first three tabs.")

    # After the first click the user has chosen only one of the two dates
    if len(dates) < 2:
        st.info("Choose also the end date.")
        st.stop()

    df = df[df["date"].between(str(dates[0]), str(dates[1]))]
    df = df[df["hour"].between(hour_from, hour_to)]
    if day_types:
        df = df[df["day_type"].isin(day_types)]
    return df


# ---------- Tabs ----------

def tab_overview(df: pd.DataFrame) -> None:
    st.subheader("Sometimes electricity costs less than nothing")
    st.write(
        "On sunny days Poland produces more solar energy than it can use. "
        "The market price falls below zero and the grid operator (PSE) "
        "switches off solar and wind farms. I check **when this happens** and "
        "**how much a household can save** by using energy at a better hour.")

    negative = df["price"] < 0
    lost_mw = df["solar_curtailed_mw"].sum() + df["wind_curtailed_mw"].sum()
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Average price", f"{df['price'].mean():,.0f}")
    col2.metric("Lowest price", f"{df['price'].min():,.0f}")
    col3.metric("Negative hours", f"{negative.sum() * SLOT_HOURS:,.0f}")
    col4.metric("Lost GWh", f"{lost_mw * SLOT_HOURS / 1000:,.0f}")
    st.caption("Prices are in PLN/MWh without VAT. Lost GWh is the energy of "
               "switched-off solar and wind farms, this data starts on 24 September 2024.")

    left, right = st.columns(2)
    with left:
        show_plot(plot_price_distribution(df))
    with right:
        show_plot(plot_hourly_profile(df))

    st.markdown("#### Price classes")
    classes = df["price"].apply(classify_price).value_counts(normalize=True)
    order = ["Negative", "Cheap", "Normal", "Expensive"]
    shares = (classes.reindex(order).fillna(0) * 100).round(1)
    st.dataframe(shares.rename("% of time"))
    st.caption(f"Cheap: 0-{CHEAP_LIMIT}, normal: {CHEAP_LIMIT}-"
               f"{EXPENSIVE_LIMIT}, expensive: from {EXPENSIVE_LIMIT} PLN/MWh.")


def tab_negative(df: pd.DataFrame) -> None:
    st.subheader("When is the price negative?")
    left, right = st.columns(2)
    with left:
        show_plot(plot_negative_heatmap(df))
        show_plot(plot_day_types(df))
    with right:
        show_plot(plot_negative_hours(df))
        show_plot(plot_renewables_vs_price(df))

    st.markdown("#### Can the calendar alone predict it?")
    st.write("My rule uses no prices. **High** risk is March-September, "
             "10:00-15:59, on a weekend or holiday. The same hours on a "
             "workday are **Medium**, everything else is **Low**.")
    st.dataframe(check_risk_rule(df))

    if st.checkbox("Show the correlation matrix"):
        try:
            show_plot(plot_correlation(df))
        except ValueError as error:
            st.warning(f"{error}. Choose a wider range of dates or hours.")


def tab_curtailment(df: pd.DataFrame) -> None:
    st.subheader("Green energy that was never produced")
    data = df.dropna(subset=["solar_curtailed_mw"])
    if data.empty:
        st.warning("There is no data before 24 September 2024.")
        return

    columns = {"solar_curtailed_mw": "solar_lost_gwh",
               "wind_curtailed_mw": "wind_lost_gwh"}
    monthly = data.groupby(["year", "month"])[list(columns)].sum()
    monthly = (monthly * SLOT_HOURS / 1000).rename(columns=columns)
    show_plot(plot_curtailment_trend(monthly.reset_index()))

    lost = monthly["solar_lost_gwh"].sum()
    produced = data["solar_mw"].sum() * SLOT_HOURS / 1000
    if lost + produced > 0:
        share = lost / (lost + produced) * 100
        st.write(f"In the selected period **{share:.1f}%** of the possible "
                 "solar energy was switched off.")
    st.dataframe(monthly.round(1).reset_index(), hide_index=True)


def tab_planner(hourly: pd.DataFrame) -> None:
    st.subheader("When should I start it?")
    st.write("The prices for the next day are published in the early afternoon, "
             "so a household with a dynamic tariff can plan one day ahead.")

    left, right = st.columns([1, 2])
    with left:
        names = [item.name for item in APPLIANCES]
        name = st.selectbox("Appliance", names)
        item = APPLIANCES[names.index(name)]

        all_dates = pd.to_datetime(hourly["date"]).dt.date
        date = st.date_input("Day", pd.to_datetime("2026-06-14").date(),
                             min_value=all_dates.min(),
                             max_value=all_dates.max())
        energy = st.number_input("Energy per cycle (kWh)", 0.1, 100.0,
                                 item.energy_kwh, step=0.1)

        day = hourly[hourly["date"] == str(date)]
        hours = day["hour"].tolist()
        prices = day["price"].tolist()
        # The cycle has to end before midnight
        possible = hours[:len(hours) - item.duration_hours + 1]
        usual = st.selectbox("Usual start hour", possible,
                             index=possible.index(item.usual_start))

    usual_position = hours.index(usual)
    best_position = find_cheapest_start(prices, item.duration_hours)
    usual_cost = energy_cost(
        energy, window_price(prices, usual_position, item.duration_hours))
    best_cost = energy_cost(
        energy, window_price(prices, best_position, item.duration_hours))

    with right:
        col1, col2, col3 = st.columns(3)
        col1.metric("Best start", f"{hours[best_position]:02d}:00")
        col2.metric("Cost (PLN)", f"{best_cost:.2f}")
        col3.metric("You save (PLN)", f"{usual_cost - best_cost:.2f}")

        colors = [BLUE] * len(prices)
        for position in range(item.duration_hours):
            colors[usual_position + position] = ORANGE
        for position in range(item.duration_hours):
            colors[best_position + position] = GREEN
        fig, ax = plt.subplots(figsize=(8, 3.8))
        ax.bar(range(len(prices)), prices, color=colors)
        ax.axhline(0, color="black", linewidth=1)
        ax.set_xticks(range(len(hours)), hours)
        ax.set_title(f"Prices on {date} (green = best, orange = usual)")
        ax.set_xlabel("Hour")
        ax.set_ylabel("PLN/MWh")
        fig.tight_layout()
        show_plot(fig)

    day_type = run_query("SELECT day_type FROM days WHERE date = ?",
                         (str(date),))["day_type"].iloc[0]
    risk = negative_price_risk(date.month, 12, day_type)
    streak = longest_negative_streak(prices) / SLOT_HOURS  # hourly prices here
    st.caption(f"{day_type}. Calendar risk of a negative price at noon: {risk}."
               f" Longest time below zero on this day: {streak:.0f} h.")

    st.markdown("#### What does it give in a whole year?")
    costs = load_yearly_costs(hourly)
    show_plot(plot_strategies(costs))
    st.dataframe(costs.round(0))
    st.caption("PLN per year, the average of the whole period. Only the energy "
               "itself with VAT: no network fees and no margin of the seller. "
               "Energy use and number of cycles are my assumptions.")


def tab_sql() -> None:
    st.subheader("SQL queries")
    st.write("These queries run directly on the SQLite database. "
             "The sidebar filters do not change them.")
    queries = {
        "Every month: prices and switched-off energy": QUERY_MONTHLY,
        "Workdays, weekends and holidays": QUERY_DAY_TYPES,
        "Days with the most negative hours": QUERY_EXTREME_DAYS,
    }
    query = queries[st.selectbox("Choose a query", list(queries))]

    params = ()
    if query == QUERY_EXTREME_DAYS:
        params = (st.slider("Minimum number of negative hours", 1, 15, 6),)
    st.code(query.strip(), language="sql")
    st.dataframe(run_query(query, params), hide_index=True)


# ---------- Main part ----------

def main() -> None:
    st.title("When does electricity in Poland cost less than zero?")
    st.caption("Data: PSE open API, 1 July 2024 - 28 December 2026")

    try:
        data, hourly = load_data()
    except FileNotFoundError:
        st.error("There is no data yet. Run first: python pipeline.py")
        st.stop()

    filtered = filter_data(data)
    names = ["Overview", "Negative prices", "Switched-off energy",
             "Appliance planner", "SQL"]
    overview, negative, curtailment, planner, sql = st.tabs(names)

    for tab, show in [(overview, tab_overview), (negative, tab_negative),
                      (curtailment, tab_curtailment)]:
        with tab:
            if filtered.empty:
                st.warning("No data for these filters.")
            else:
                show(filtered)
    with planner:
        tab_planner(hourly)
    with sql:
        tab_sql()


if __name__ == "__main__":
    main()
