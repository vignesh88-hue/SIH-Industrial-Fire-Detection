from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api.config import Settings
from api.main import create_app

BACKEND_DIR = Path(__file__).resolve().parent.parent
# Frozen copy of the 2026-08-27..09-25 run, so tests do not change when the
# scheduled refresh rewrites Backend/data.
DATA_DIR = Path(__file__).resolve().parent / "fixtures" / "snapshot"
MODEL_FILE = BACKEND_DIR / "model" / "industrial_fire_rf.pkl"
OSM_BLIND_MODEL_FILE = BACKEND_DIR / "model" / "industrial_fire_osm_blind_rf.pkl"
METRICS_FILE = BACKEND_DIR / "model" / "metrics.json"
FIXTURES = Path(__file__).resolve().parent / "fixtures"


@pytest.fixture(scope="session")
def saved_predictions():
    """Predictions produced by the original pipeline run (regression reference)."""
    return pd.read_csv(DATA_DIR / "predictions_final.csv")


@pytest.fixture(scope="session")
def saved_features():
    return pd.read_csv(DATA_DIR / "final_features.csv")


@pytest.fixture(scope="session")
def saved_history():
    return pd.read_csv(DATA_DIR / "firms_history.csv")


def make_client(predictions_file, tmp_path, metrics_file=None):
    settings = Settings(
        predictions_file=predictions_file,
        model_file=MODEL_FILE,
        osm_blind_model_file=OSM_BLIND_MODEL_FILE,
        metrics_file=metrics_file or METRICS_FILE,
        cors_origins=("http://localhost:5173",),
    )
    return TestClient(create_app(settings))


@pytest.fixture
def client(tmp_path):
    return make_client(DATA_DIR / "predictions_final.csv", tmp_path)


@pytest.fixture
def client_factory(tmp_path):
    return lambda path: make_client(path, tmp_path)


def detection(**overrides):
    row = {
        "latitude": 21.1,
        "longitude": 72.6,
        "acq_date": "2026-09-01",
        "acq_time": 2121,
        "frp": 5.0,
        "bright_ti4": 320.0,
        "bright_ti5": 290.0,
    }
    row.update(overrides)
    return row


@pytest.fixture(autouse=True)
def no_osm_bundle(monkeypatch, tmp_path):
    """Tests control OSM data explicitly; ignore the committed regional bundle."""
    import pipeline.osm_bundle as osm_bundle

    original = osm_bundle.OsmBundle
    monkeypatch.setattr(osm_bundle, "OsmBundle", lambda path=None: original(path=tmp_path / "no_bundle.json.gz"))
