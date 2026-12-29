"""Step 1: download the raw reports from the public PSE API."""
import logging

import pandas as pd
import requests

from src.config import API_URL, END_DATE, RAW_DIR, REPORTS, START_DATE

logger = logging.getLogger(__name__)

PAGE_SIZE = 20000
TIMEOUT_SECONDS = 90


def fetch_report(report: str, start: str = START_DATE,
                 end: str = END_DATE) -> pd.DataFrame:
    """Download one report for the given dates.

    The API returns the data in pages. Every page has a link to the next
    one, so the loop runs until there is no link left.
    """
    url = f"{API_URL}/{report}"
    params = {
        "$filter": f"business_date ge '{start}' and business_date le '{end}'",
        "$first": PAGE_SIZE,
    }
    rows = []

    while url:
        response = requests.get(url, params=params, timeout=TIMEOUT_SECONDS)
        response.raise_for_status()      # stop on errors like 404 or 500
        page = response.json()
        rows.extend(page["value"])
        url = page.get("nextLink")
        params = None                    # the next link already has them

    if not rows:
        raise ValueError(f"The API returned no rows for report '{report}'")
    return pd.DataFrame(rows)


def download_all(force: bool = False) -> None:
    """Save every report as a CSV file. Existing files are not repeated."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    for report, file_name in REPORTS.items():
        path = RAW_DIR / file_name
        if path.exists() and not force:
            logger.info("%s already exists, skipping", file_name)
            continue
        df = fetch_report(report)
        df.to_csv(path, index=False)
        logger.info("%s: %d rows saved", file_name, len(df))
