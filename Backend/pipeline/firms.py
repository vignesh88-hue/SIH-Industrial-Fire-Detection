"""Stage 1: download NASA FIRMS active-fire detections."""

import logging
import os
from io import StringIO

import pandas as pd

from .config import ENV_FILE, FIRMS_AREA, FIRMS_BASE_URL, FIRMS_MAX_DAY_RANGE, FIRMS_SOURCE
from .utils import http_request, load_env_file

log = logging.getLogger(__name__)


def get_firms_map_key():
    """Read the FIRMS MAP_KEY from the environment or Backend/.env (never prompts, so it runs unattended)."""
    load_env_file()
    map_key = os.getenv("FIRMS_MAP_KEY", "").strip()
    if not map_key:
        raise RuntimeError(
            f"FIRMS_MAP_KEY is not set. Set the environment variable or add 'FIRMS_MAP_KEY=...' to {ENV_FILE}."
        )
    return map_key


def download_firms_data(start_date, end_date, area=FIRMS_AREA, source=FIRMS_SOURCE):
    """Download FIRMS detections between two dates (inclusive) in 5-day chunks."""
    map_key = get_firms_map_key()
    start, end = pd.Timestamp(start_date), pd.Timestamp(end_date)

    log.info("Downloading FIRMS %s for %s, %s -> %s", source, area, start.date(), end.date())

    chunks = []
    current = start
    while current <= end:
        day_range = min(FIRMS_MAX_DAY_RANGE, (end - current).days + 1)
        date_string = current.strftime("%Y-%m-%d")
        url = f"{FIRMS_BASE_URL}/{map_key}/{source}/{area}/{day_range}/{date_string}"
        response = http_request("GET", url)

        # FIRMS returns errors (e.g. invalid key) as plain text with HTTP 200.
        if not response.text.lstrip().startswith("latitude"):
            raise RuntimeError(f"FIRMS API error: {response.text.strip()[:200]}")

        chunk = pd.read_csv(StringIO(response.text))
        log.info("  %s (+%d days): %d detections", date_string, day_range, len(chunk))
        chunks.append(chunk)
        current += pd.Timedelta(days=day_range)

    df = pd.concat(chunks, ignore_index=True) if chunks else pd.DataFrame()
    if df.empty:
        return df

    df = df.drop_duplicates().reset_index(drop=True)
    df["acq_date"] = pd.to_datetime(df["acq_date"]).dt.strftime("%Y-%m-%d")
    log.info("Downloaded %d FIRMS detections.", len(df))
    return df
