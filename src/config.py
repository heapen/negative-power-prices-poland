"""Paths, constants and assumptions used in the whole project."""
from pathlib import Path

# ---------- Paths ----------
BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
CLEAN_DIR = BASE_DIR / "data" / "clean"
PLOTS_DIR = BASE_DIR / "plots"
DB_PATH = BASE_DIR / "project.db"

# ---------- Data source: PSE, the Polish grid operator ----------
API_URL = "https://api.raporty.pse.pl/api"
START_DATE = "2024-07-01"
END_DATE = "2026-12-28"      # fixed, so everybody gets the same results
TIMEZONE = "Europe/Warsaw"

# Report name in the API -> file name in data/raw
REPORTS = {
    "rce-pln": "prices.csv",         # market price of energy
    "his-wlk-cal": "grid.csv",       # demand, solar and wind generation
    "poze-redoze": "curtailment.csv",  # solar and wind switched off by PSE
}

# ---------- Units ----------
SLOT_HOURS = 0.25            # one row of data is 15 minutes
VAT = 0.23

# ---------- Price classes in PLN/MWh ----------
# 300 and 600 are round numbers close to the quartiles (386 and 605)
CHEAP_LIMIT = 300
EXPENSIVE_LIMIT = 600

# ---------- Polish public holidays in the analysed period ----------
FIXED_HOLIDAYS = ["01-01", "01-06", "05-01", "05-03", "08-15",
                  "11-01", "11-11", "12-25", "12-26"]
# Easter Monday, Corpus Christi, and Christmas Eve (a day off since 2025)
OTHER_HOLIDAYS = ["2025-04-21", "2025-06-19", "2025-12-24",
                  "2026-04-06", "2026-06-04", "2026-12-24"]
