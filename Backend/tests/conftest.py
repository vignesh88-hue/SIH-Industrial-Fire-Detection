from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api.config import Settings
from api.main import create_app

BACKEND_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BACKEND_DIR / "data"
MODEL_FILE = BACKEND_DIR / "model" / "industrial_fire_rf.pkl"


@pytest.fixture(scope="session")
def saved_predictions():
    """Predictions produced by the original pipeline run (regression reference)."""
    return pd.read_csv(DATA_DIR / "predictions_final.csv")


@pytest.fixture(scope="session")
def saved_history():
    return pd.read_csv(DATA_DIR / "firms_history.xls")  # CSV content, legacy extension


def make_client(predictions_file, tmp_path):
    settings = Settings(
        predictions_file=predictions_file,
        model_file=MODEL_FILE,
        metrics_file=tmp_path / "missing_metrics.json",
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
