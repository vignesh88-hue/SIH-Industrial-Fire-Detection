"""
SIH-2026 Industrial Fire Detection Pipeline
===========================================

End-to-end, non-interactive pipeline:

    1. Download NASA FIRMS detections for the target window
       (plus a 29-day look-back so temporal features are complete).
    2. Compute temporal persistence features.
    3. Compute OpenStreetMap infrastructure features (cached per grid cell).
    4. Score detections with the trained Random Forest model.
    5. Write data/predictions_final.csv, which the API serves.

Usage
-----
    # FIRMS key from the environment or Backend/.env (FIRMS_MAP_KEY=...)
    python pipeline.py                      # last 30 days ending today (UTC)
    python pipeline.py --days 10
    python pipeline.py --start 2026-08-27 --end 2026-09-25
    python pipeline.py --interval-hours 6   # keep running, refresh every 6 h
"""

import argparse
import json
import logging
import os
import sys
import time
from io import StringIO
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import requests
from sklearn.neighbors import BallTree


# ============================================================
# CONFIGURATION
# ============================================================

FIRMS_SOURCE = "VIIRS_NOAA21_NRT"
FIRMS_AREA = "68,20,74,25"          # Gujarat: west, south, east, north
FIRMS_MAX_DAY_RANGE = 5             # FIRMS area API limit per request

TEMPORAL_WINDOW_DAYS = 30
RECENT_WINDOW_DAYS = 7
TEMPORAL_RADIUS_KM = 1.0
OSM_COUNT_RADIUS_KM = 2.0
OSM_GRID_SIZE = 0.1                 # degrees

PREDICTION_THRESHOLD = 0.50
HIGH_RISK_THRESHOLD = 0.70
MODERATE_RISK_THRESHOLD = 0.40

EARTH_RADIUS_KM = 6371.0

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
OSM_CACHE_DIR = DATA_DIR / "osm_cache"
MODEL_DIR = BASE_DIR / "model"

MODEL_FILE = MODEL_DIR / "industrial_fire_rf.pkl"
FIRMS_HISTORY_FILE = DATA_DIR / "firms_history.csv"
FINAL_FEATURES_FILE = DATA_DIR / "final_features.csv"
PREDICTIONS_FILE = DATA_DIR / "predictions_final.csv"
ENV_FILE = BASE_DIR / ".env"

OVERPASS_URLS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://z.overpass-api.de/api/interpreter",
]
HTTP_HEADERS = {"User-Agent": "SIH-Industrial-Fire-Detection/1.0"}

OSM_COLUMNS = [
    "nearest_industrial_km",
    "nearest_power_plant_km",
    "nearest_storage_tank_km",
    "nearest_chimney_km",
    "storage_tank_count_2km",
    "chimney_count_2km",
    "substation_count_2km",
]

log = logging.getLogger("pipeline")


# ============================================================
# HELPERS
# ============================================================

def load_env_file(path=ENV_FILE):
    """Load KEY=VALUE lines from Backend/.env without overriding real env vars."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def get_firms_map_key():
    """Read the FIRMS MAP_KEY from the environment or Backend/.env (never prompts, so it runs unattended)."""
    load_env_file()
    map_key = os.getenv("FIRMS_MAP_KEY", "").strip()

    if not map_key:
        raise RuntimeError(
            "FIRMS_MAP_KEY is not set. Set the environment variable or add "
            f"'FIRMS_MAP_KEY=...' to {ENV_FILE}."
        )
    return map_key


def http_request(method, url, retries=3, backoff=5, **kwargs):
    """HTTP request with retries and exponential backoff."""
    kwargs.setdefault("timeout", 120)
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
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = (
        np.sin((lat2 - lat1) / 2) ** 2
        + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_KM * np.arcsin(np.sqrt(a))


def write_csv_atomic(df, path):
    """Write to a temp file then rename, so the API never reads a half-written file."""
    tmp = path.with_suffix(path.suffix + ".tmp")
    df.to_csv(tmp, index=False)
    os.replace(tmp, path)


# ============================================================
# 1. NASA FIRMS DOWNLOAD
# ============================================================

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
        url = (
            "https://firms.modaps.eosdis.nasa.gov/api/area/csv/"
            f"{map_key}/{source}/{area}/{day_range}/{date_string}"
        )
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


# ============================================================
# 2. TEMPORAL FEATURES
# ============================================================

def compute_temporal_features(targets, history, radius_km=TEMPORAL_RADIUS_KM):
    """
    Persistence features for each target detection, computed from `history`
    detections within `radius_km` on the detection date and the previous
    29 days (same definition the model was trained with).
    """
    empty = {
        "active_days_30d": 0,
        "active_day_ratio_30d": 0.0,
        "total_detections_30d": 0,
        "max_frp_30d": 0.0,
        "mean_frp_30d": 0.0,
        "recent_active_days_7d": 0,
        "recent_detections_7d": 0,
        "recent_mean_frp_7d": 0.0,
    }
    if targets.empty:
        return pd.DataFrame(columns=list(empty))
    if history.empty:
        return pd.DataFrame([empty] * len(targets))

    hist_dates = pd.to_datetime(history["acq_date"]).values.astype("datetime64[D]")
    hist_frp = history["frp"].to_numpy(dtype=float)
    tree = BallTree(np.radians(history[["latitude", "longitude"]].to_numpy()), metric="haversine")

    target_coords = np.radians(targets[["latitude", "longitude"]].to_numpy())
    neighbours = tree.query_radius(target_coords, r=radius_km / EARTH_RADIUS_KM)
    target_dates = pd.to_datetime(targets["acq_date"]).values.astype("datetime64[D]")

    rows = []
    for idx, date in zip(neighbours, target_dates):
        dates = hist_dates[idx]
        in_window = (dates >= date - np.timedelta64(TEMPORAL_WINDOW_DAYS - 1, "D")) & (dates <= date)
        if not in_window.any():
            rows.append(dict(empty))
            continue

        window_dates = dates[in_window]
        window_frp = hist_frp[idx][in_window]
        recent = window_dates >= date - np.timedelta64(RECENT_WINDOW_DAYS - 1, "D")
        active_days = len(np.unique(window_dates))

        rows.append({
            "active_days_30d": active_days,
            "active_day_ratio_30d": active_days / float(TEMPORAL_WINDOW_DAYS),
            "total_detections_30d": int(in_window.sum()),
            "max_frp_30d": float(window_frp.max()),
            "mean_frp_30d": float(window_frp.mean()),
            "recent_active_days_7d": len(np.unique(window_dates[recent])),
            "recent_detections_7d": int(recent.sum()),
            "recent_mean_frp_7d": float(window_frp[recent].mean()) if recent.any() else 0.0,
        })

    return pd.DataFrame(rows)


# ============================================================
# 3. OPENSTREETMAP FEATURES
# ============================================================

def grid_cell(lat, lon):
    """Integer index of the grid cell containing a point."""
    return int(np.floor(lat / OSM_GRID_SIZE)), int(np.floor(lon / OSM_GRID_SIZE))


def query_overpass(south, west, north, east):
    """Query Overpass for infrastructure in a bounding box. Returns None if all servers fail."""
    bbox = f"{south:.4f},{west:.4f},{north:.4f},{east:.4f}"
    query = f"""
    [out:json][timeout:90];
    (
      nwr["landuse"="industrial"]({bbox});
      nwr["industrial"]({bbox});
      nwr["power"="plant"]({bbox});
      nwr["man_made"="storage_tank"]({bbox});
      nwr["man_made"="chimney"]({bbox});
      nwr["power"="substation"]({bbox});
    );
    out center;
    """
    for url in OVERPASS_URLS:
        try:
            response = http_request("POST", url, retries=2, data={"data": query}, timeout=180)
            return response.json().get("elements", [])
        except (requests.exceptions.RequestException, ValueError) as error:
            log.warning("    Overpass %s failed: %s", url, type(error).__name__)
    return None


class OsmGridCache:
    """Per-cell disk cache of Overpass results. Failed cells are not cached, so they retry next run."""

    def __init__(self, cache_dir=OSM_CACHE_DIR):
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.memory = {}
        self.failed = set()

    def get(self, cell):
        if cell in self.memory:
            return self.memory[cell]

        cache_file = self.cache_dir / f"cell_{cell[0]}_{cell[1]}.json"
        if cache_file.exists():
            elements = json.loads(cache_file.read_text(encoding="utf-8"))
        else:
            south, west = cell[0] * OSM_GRID_SIZE, cell[1] * OSM_GRID_SIZE
            log.info("  Querying OSM cell %s", cell)
            elements = query_overpass(south, west, south + OSM_GRID_SIZE, west + OSM_GRID_SIZE)
            if elements is None:
                self.failed.add(cell)
            else:
                cache_file.write_text(json.dumps(elements), encoding="utf-8")
                time.sleep(1)  # be polite to public Overpass servers

        self.memory[cell] = elements
        return elements

    def around(self, lat, lon):
        """
        Elements from the point's cell and its 8 neighbours (so features near
        cell edges are correct), de-duplicated. Returns None if any cell failed.
        """
        ci, cj = grid_cell(lat, lon)
        merged = {}
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                elements = self.get((ci + di, cj + dj))
                if elements is None:
                    return None
                for element in elements:
                    merged[(element.get("type"), element.get("id"))] = element
        return list(merged.values())


def extract_osm_features(latitude, longitude, osm_elements, radius_km=OSM_COUNT_RADIUS_KM):
    """Convert OSM elements into numerical infrastructure features for one detection."""
    if osm_elements is None:
        # OSM unavailable: unknown, not "no infrastructure". The model handles NaN.
        return {column: np.nan for column in OSM_COLUMNS}

    distances = {"industrial": [], "power_plant": [], "storage_tank": [], "chimney": []}
    counts = {"storage_tank": 0, "chimney": 0, "substation": 0}

    for element in osm_elements:
        tags = element.get("tags", {})
        point = element if "lat" in element else element.get("center", {})
        element_lat, element_lon = point.get("lat"), point.get("lon")
        if element_lat is None or element_lon is None:
            continue

        distance = float(haversine_distance_km(latitude, longitude, element_lat, element_lon))
        near = distance <= radius_km

        if tags.get("landuse") == "industrial" or "industrial" in tags:
            distances["industrial"].append(distance)
        if tags.get("power") == "plant":
            distances["power_plant"].append(distance)
        if tags.get("man_made") == "storage_tank":
            distances["storage_tank"].append(distance)
            counts["storage_tank"] += near
        if tags.get("man_made") == "chimney":
            distances["chimney"].append(distance)
            counts["chimney"] += near
        if tags.get("power") == "substation":
            counts["substation"] += near

    def nearest(values):
        return min(values) if values else np.nan

    return {
        "nearest_industrial_km": nearest(distances["industrial"]),
        "nearest_power_plant_km": nearest(distances["power_plant"]),
        "nearest_storage_tank_km": nearest(distances["storage_tank"]),
        "nearest_chimney_km": nearest(distances["chimney"]),
        "storage_tank_count_2km": counts["storage_tank"],
        "chimney_count_2km": counts["chimney"],
        "substation_count_2km": counts["substation"],
    }


def compute_osm_features(targets):
    cache = OsmGridCache()
    rows = []
    for i, (lat, lon) in enumerate(zip(targets["latitude"], targets["longitude"])):
        if i % 50 == 0:
            log.info("  OSM features %d/%d", i + 1, len(targets))
        rows.append(extract_osm_features(lat, lon, cache.around(lat, lon)))

    osm_df = pd.DataFrame(rows, columns=OSM_COLUMNS)
    osm_df["osm_data_available"] = osm_df[OSM_COLUMNS].notna().any(axis=1).astype(int)

    if cache.failed:
        log.warning(
            "OSM unavailable for %d cell(s); %d detections have missing OSM features "
            "(will be retried on the next run).",
            len(cache.failed), int((osm_df["osm_data_available"] == 0).sum()),
        )
    return osm_df


# ============================================================
# 4. PREDICTION
# ============================================================

def classify_risk(probability):
    if probability >= HIGH_RISK_THRESHOLD:
        return "High"
    if probability >= MODERATE_RISK_THRESHOLD:
        return "Moderate"
    return "Low"


def predict(features, model_file=MODEL_FILE):
    model = joblib.load(model_file)
    feature_names = list(model.feature_names_in_)

    result = features.copy()
    if result.empty:
        for column in ("probability_industrial", "prediction", "risk_level"):
            result[column] = pd.Series(dtype=object)
        return result

    missing = [c for c in feature_names if c not in features.columns]
    if missing:
        raise ValueError(f"Feature columns missing for the model: {missing}")

    X = result[feature_names].astype(float)
    positive = list(model.classes_).index(1)
    result["probability_industrial"] = model.predict_proba(X)[:, positive]
    result["prediction"] = (result["probability_industrial"] >= PREDICTION_THRESHOLD).astype(int)
    result["risk_level"] = result["probability_industrial"].apply(classify_risk)
    return result


# ============================================================
# PIPELINE
# ============================================================

def run_pipeline(start_date, end_date):
    start, end = pd.Timestamp(start_date).normalize(), pd.Timestamp(end_date).normalize()
    if start > end:
        raise ValueError("start date must be on or before end date")

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    # Download extra look-back days so detections at the start of the window
    # have a full 30-day history.
    history_start = start - pd.Timedelta(days=TEMPORAL_WINDOW_DAYS - 1)
    history = download_firms_data(history_start, end)
    if not history.empty:
        write_csv_atomic(history, FIRMS_HISTORY_FILE)

    if history.empty:
        targets = pd.DataFrame(columns=["latitude", "longitude", "acq_date", "frp"])
    else:
        target_mask = pd.to_datetime(history["acq_date"]).between(start, end)
        targets = history[target_mask].reset_index(drop=True)
    log.info("%d detections in target window %s -> %s", len(targets), start.date(), end.date())

    log.info("Computing temporal features...")
    temporal_df = compute_temporal_features(targets, history)

    log.info("Computing OSM infrastructure features...")
    osm_df = compute_osm_features(targets)

    features = pd.concat(
        [targets.reset_index(drop=True), temporal_df, osm_df], axis=1
    )
    write_csv_atomic(features, FINAL_FEATURES_FILE)

    log.info("Scoring detections...")
    predictions = predict(features)
    write_csv_atomic(predictions, PREDICTIONS_FILE)

    if not predictions.empty:
        log.info("Risk levels: %s", predictions["risk_level"].value_counts().to_dict())
    log.info("Wrote %d predictions to %s", len(predictions), PREDICTIONS_FILE)
    return predictions


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="SIH industrial fire detection pipeline")
    parser.add_argument("--start", help="Target start date YYYY-MM-DD")
    parser.add_argument("--end", help="Target end date YYYY-MM-DD (default: today, UTC)")
    parser.add_argument("--days", type=int, default=30,
                        help="Window length ending at --end when --start is not given (default 30)")
    parser.add_argument("--interval-hours", type=float, default=0,
                        help="Re-run continuously every N hours (rolling window). 0 = run once.")
    return parser.parse_args(argv)


def resolve_dates(args):
    end = pd.Timestamp(args.end) if args.end else pd.Timestamp.now(tz="UTC").tz_localize(None).normalize()
    start = pd.Timestamp(args.start) if args.start else end - pd.Timedelta(days=args.days - 1)
    return start, end


def main(argv=None):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args(argv)

    if args.interval_hours <= 0:
        run_pipeline(*resolve_dates(args))
        return 0

    if args.start or args.end:
        log.warning("--start/--end are ignored in --interval-hours mode; using a rolling %d-day window.", args.days)
        args.start = args.end = None

    while True:
        try:
            run_pipeline(*resolve_dates(args))
        except Exception:
            log.exception("Pipeline run failed; keeping previous predictions.")
        log.info("Next run in %.1f hours.", args.interval_hours)
        time.sleep(args.interval_hours * 3600)


if __name__ == "__main__":
    sys.exit(main())
