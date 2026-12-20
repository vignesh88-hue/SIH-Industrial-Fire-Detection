"""Small helpers shared by pipeline stages."""

import logging
import os
import time

import numpy as np
import requests

from .config import EARTH_RADIUS_KM, ENV_FILE, HTTP_HEADERS

log = logging.getLogger(__name__)


def load_env_file(path=ENV_FILE):
    """Load KEY=VALUE lines from Backend/.env without overriding real environment variables."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


# (connect, read) seconds: an unreachable host fails fast, a slow download still has time to finish.
DEFAULT_TIMEOUT = (15, 120)


def http_request(method, url, retries=4, backoff=30, **kwargs):
    """HTTP request with retries and exponential backoff; client errors (4xx except 429) fail immediately.

    The defaults wait 30s, 60s, then 120s between attempts, so a few minutes of network or
    server outage does not fail a scheduled refresh.
    """
    kwargs.setdefault("timeout", DEFAULT_TIMEOUT)
    kwargs.setdefault("headers", HTTP_HEADERS)
    for attempt in range(1, retries + 1):
        try:
            response = requests.request(method, url, **kwargs)
            response.raise_for_status()
            return response
        except requests.exceptions.RequestException as error:
            status = getattr(error.response, "status_code", None)
            client_error = status is not None and 400 <= status < 500 and status != 429
            if attempt == retries or client_error:
                raise
            wait = backoff * 2 ** (attempt - 1)
            log.warning("Request failed (%s), retrying in %ss...", type(error).__name__, wait)
            time.sleep(wait)


def haversine_distance_km(lat1, lon1, lat2, lon2):
    """Great-circle distance in km. Accepts scalars or numpy arrays."""
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_KM * np.arcsin(np.sqrt(a))


def write_csv_atomic(df, path):
    """Write to a temp file then rename, so readers never see a half-written file."""
    tmp = path.with_suffix(path.suffix + ".tmp")
    df.to_csv(tmp, index=False)
    os.replace(tmp, path)
