"""API settings, read from environment variables."""

import os
from dataclasses import dataclass, field
from pathlib import Path

from pipeline import config as pipeline_config

DEFAULT_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "https://sih-industrial-fire-detection-frontend.onrender.com",
)


def _split(value):
    return [item.strip() for item in value.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    predictions_file: Path = field(
        default_factory=lambda: Path(os.getenv("PREDICTIONS_FILE", pipeline_config.PREDICTIONS_FILE))
    )
    model_file: Path = field(default_factory=lambda: Path(os.getenv("MODEL_FILE", pipeline_config.MODEL_FILE)))
    osm_blind_model_file: Path = field(
        default_factory=lambda: Path(os.getenv("OSM_BLIND_MODEL_FILE", pipeline_config.OSM_BLIND_MODEL_FILE))
    )
    metrics_file: Path = field(default_factory=lambda: Path(os.getenv("METRICS_FILE", pipeline_config.METRICS_FILE)))
    cors_origins: tuple = field(default_factory=lambda: DEFAULT_ORIGINS + tuple(_split(os.getenv("CORS_ORIGINS", ""))))
