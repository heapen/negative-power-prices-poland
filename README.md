# When does electricity in Poland cost less than zero?

On sunny days Poland produces more solar energy than it can use. The market price falls below zero and the grid operator switches off solar and wind farms. This project answers two questions:

1. **When** do negative prices happen?
2. **How much can a household save** by using energy at a better hour?

**Live app:** https://negative-power-prices-poland.streamlit.app

## Main results (July 2024 - December 2026)

- The price was negative for **827 hours**: 353.5 hours in 2025 and 338.25 hours in 2026 (until 28 December).
- It happens mostly in March-September around midday. In April at noon the price is negative about half of the time.
- On holidays the price is negative 12.1% of the time, on workdays only 1.8%.
- **Noon is cheaper than the night.** Starting a dishwasher at 12:00 instead of 20:00 cuts the cost of energy by about 54%, starting it at 01:00 by about 36%.

## Dataset

Open data of PSE (Polskie Sieci Elektroenergetyczne), the Polish grid operator. No account or API key is needed.

- Website: https://raporty.pse.pl
- API: https://api.raporty.pse.pl

| Report | Content | Rows |
|---|---|---|
| [`rce-pln`](https://api.raporty.pse.pl/api/rce-pln) | market price of energy (RCE) | 87,460 |
| [`his-wlk-cal`](https://api.raporty.pse.pl/api/his-wlk-cal) | demand, solar and wind generation | 87,460 |
| [`poze-redoze`](https://api.raporty.pse.pl/api/poze-redoze) | solar and wind power switched off by PSE | 79,300 |

One row is 15 minutes. The data is not in the .zip file: the first step downloads it.

## How to run

Python 3.12 was used.

```bash
pip install -r requirements.txt
python pipeline.py
streamlit run app.py
```

`pipeline.py` runs these steps in this order. You can also run them one by one:

| Order | Command | What it does |
|---|---|---|
| 1 | `python pipeline.py download` | API -> `data/raw/` |
| 2 | `python pipeline.py clean` | `data/raw/` -> `data/clean/` |
| 3 | `python pipeline.py database` | `data/clean/` -> `project.db` |
| 4 | `python pipeline.py plots` | `project.db` -> `plots/` |

Tests: `python -m pytest`

## Files

| File | Description |
|---|---|
| `app.py` | Streamlit dashboard |
| `pipeline.py` | runs all steps or the selected ones |
| `src/config.py` | paths, dates, limits and holidays |
| `src/download.py` | downloads the reports page by page |
| `src/cleaning.py` | time zones, missing values, data types, three clean tables |
| `src/logic.py` | business rules: price classes, risk, cheapest hours, cost |
| `src/database.py` | SQLite tables and all SQL queries |
| `src/analysis.py` | matrix operations and comparison of household strategies |
| `src/plots.py` | nine plots |
| `tests/` | tests of the rules, cleaning and analysis |
| `notebooks/eda.ipynb` | exploratory analysis with conclusions |

## Database

```text
days (date) 1 --- many prices (time_utc, date) 1 --- 1 grid (time_utc)
```

## Limitations

- The savings are real only for a household with a dynamic tariff. They include VAT, but not network fees or the margin of the seller.
- Energy use of the appliances and the number of cycles are my assumptions (`src/logic.py`).
- Data about switched-off energy starts on 24 September 2024.
- The calendar rule shows a risk, it is not a forecast.
