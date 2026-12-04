"""Shared configuration for the detection pipeline and API."""

from pathlib import Path

# NASA FIRMS
FIRMS_SOURCE = "VIIRS_NOAA21_NRT"
FIRMS_AREA = "68,20,74,25"  # Gujarat: west, south, east, north
FIRMS_MAX_DAY_RANGE = 5  # FIRMS area API limit per request
FIRMS_BASE_URL = "https://firms.modaps.eosdis.nasa.gov/api/area/csv"

# Temporal features
TEMPORAL_WINDOW_DAYS = 30
RECENT_WINDOW_DAYS = 7
TEMPORAL_RADIUS_KM = 1.0

# OpenStreetMap features
OSM_COUNT_RADIUS_KM = 2.0
OSM_GRID_SIZE = 0.1  # degrees
# Cap network time per run; uncached cells fall back to the OSM-blind model and
# are fetched on later runs (the cache persists between runs).
OSM_TIME_BUDGET_MINUTES = 10
OSM_MAX_FAILURES = 5  # failed cells per run before giving up on Overpass
OVERPASS_URLS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://z.overpass-api.de/api/interpreter",
]
OSM_COLUMNS = [
    "nearest_industrial_km",
    "nearest_power_plant_km",
    "nearest_storage_tank_km",
    "nearest_chimney_km",
    "storage_tank_count_2km",
    "chimney_count_2km",
    "substation_count_2km",
]

# Industrial-source classifier
PREDICTION_THRESHOLD = 0.50
HIGH_RISK_THRESHOLD = 0.70
MODERATE_RISK_THRESHOLD = 0.40

EARTH_RADIUS_KM = 6371.0
HTTP_HEADERS = {"User-Agent": "SIH-Industrial-Fire-Detection/1.0"}

# Paths
BACKEND_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BACKEND_DIR / "data"
OSM_CACHE_DIR = DATA_DIR / "osm_cache"
OSM_BUNDLE_FILE = DATA_DIR / "osm_bundle.json.gz"
MODEL_DIR = BACKEND_DIR / "model"
ENV_FILE = BACKEND_DIR / ".env"

MODEL_FILE = MODEL_DIR / "industrial_fire_rf.pkl"
OSM_BLIND_MODEL_FILE = MODEL_DIR / "industrial_fire_osm_blind_rf.pkl"
METRICS_FILE = MODEL_DIR / "metrics.json"
FIRMS_HISTORY_FILE = DATA_DIR / "firms_history.csv"
FINAL_FEATURES_FILE = DATA_DIR / "final_features.csv"
PREDICTIONS_FILE = DATA_DIR / "predictions_final.csv"
