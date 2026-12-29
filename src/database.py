"""Step 3: load the clean tables into SQLite. Keeps all SQL queries."""
import logging
import sqlite3
from contextlib import closing

import pandas as pd

from src.config import CLEAN_DIR, DB_PATH

logger = logging.getLogger(__name__)

# days (1) --- (many) prices (1) --- (1) grid
SCHEMA = """
DROP TABLE IF EXISTS grid;
DROP TABLE IF EXISTS prices;
DROP TABLE IF EXISTS days;

CREATE TABLE days (
    date TEXT PRIMARY KEY,
    year INTEGER NOT NULL,
    month INTEGER NOT NULL,
    weekday INTEGER NOT NULL,
    season TEXT NOT NULL,
    day_type TEXT NOT NULL
);

CREATE TABLE prices (
    time_utc TEXT PRIMARY KEY,
    date TEXT NOT NULL,
    hour INTEGER NOT NULL,
    price REAL NOT NULL,
    FOREIGN KEY (date) REFERENCES days (date)
);

CREATE TABLE grid (
    time_utc TEXT PRIMARY KEY,
    demand_mw REAL NOT NULL,
    solar_mw REAL NOT NULL,
    wind_mw REAL NOT NULL,
    solar_curtailed_mw REAL,
    wind_curtailed_mw REAL,
    renewable_share REAL,
    FOREIGN KEY (time_utc) REFERENCES prices (time_utc)
);

CREATE INDEX idx_prices_date ON prices (date);
"""

# ---------- Queries ----------
# One row is 15 minutes, so COUNT * 0.25 = hours and MW * 0.25 = MWh.

QUERY_ALL = """
SELECT p.time_utc, p.date, p.hour, p.price,
       d.year, d.month, d.season, d.day_type,
       g.demand_mw, g.solar_mw, g.wind_mw, g.renewable_share,
       g.solar_curtailed_mw, g.wind_curtailed_mw
FROM prices AS p
JOIN days AS d ON p.date = d.date
JOIN grid AS g ON p.time_utc = g.time_utc
ORDER BY p.time_utc
"""

QUERY_MONTHLY = """
SELECT d.year, d.month,
       ROUND(AVG(p.price), 1) AS avg_price,
       SUM(CASE WHEN p.price < 0 THEN 1 ELSE 0 END) * 0.25 AS negative_hours,
       ROUND(SUM(g.solar_curtailed_mw) * 0.25 / 1000, 1) AS solar_lost_gwh,
       ROUND(SUM(g.wind_curtailed_mw) * 0.25 / 1000, 1) AS wind_lost_gwh
FROM prices AS p
JOIN days AS d ON p.date = d.date
JOIN grid AS g ON p.time_utc = g.time_utc
GROUP BY d.year, d.month
ORDER BY d.year, d.month
"""

QUERY_DAY_TYPES = """
SELECT d.day_type,
       COUNT(DISTINCT d.date) AS days,
       ROUND(AVG(p.price), 1) AS avg_price,
       ROUND(AVG(g.demand_mw)) AS avg_demand_mw,
       ROUND(AVG(p.price < 0) * 100, 2) AS negative_pct
FROM prices AS p
JOIN days AS d ON p.date = d.date
JOIN grid AS g ON p.time_utc = g.time_utc
GROUP BY d.day_type
ORDER BY negative_pct DESC
"""

QUERY_EXTREME_DAYS = """
SELECT d.date, d.day_type,
       SUM(CASE WHEN p.price < 0 THEN 1 ELSE 0 END) * 0.25 AS negative_hours,
       ROUND(MIN(p.price), 1) AS lowest_price,
       ROUND(MAX(g.renewable_share), 1) AS max_renewable_share
FROM prices AS p
JOIN days AS d ON p.date = d.date
JOIN grid AS g ON p.time_utc = g.time_utc
GROUP BY d.date, d.day_type
HAVING negative_hours >= ?
ORDER BY negative_hours DESC, lowest_price
"""

QUERY_HOURLY_PRICES = """
SELECT date, hour, AVG(price) AS price
FROM prices
GROUP BY date, hour
ORDER BY date, hour
"""


# ---------- Functions ----------

def create_database() -> None:
    """Create the tables and fill them with the clean CSV files."""
    # Read the files before connecting: sqlite3.connect creates an empty
    # project.db, and it would stay there if a CSV file is missing.
    # Parent tables go first because of the foreign keys.
    tables = {name: pd.read_csv(CLEAN_DIR / f"{name}.csv")
              for name in ("days", "prices", "grid")}

    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(SCHEMA)
        for name, df in tables.items():
            df.to_sql(name, conn, if_exists="append", index=False)
            logger.info("Table %s: %d rows loaded", name, len(df))
        conn.commit()


def run_query(query: str, params: tuple = ()) -> pd.DataFrame:
    """Run a SELECT query and return the result as a DataFrame."""
    if not DB_PATH.exists():
        raise FileNotFoundError(
            "No database. Run: python pipeline.py clean database")
    with closing(sqlite3.connect(DB_PATH)) as conn:
        return pd.read_sql_query(query, conn, params=params)
