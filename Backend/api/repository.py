"""Access to the predictions file written by the pipeline (cached, reloaded on change)."""

import hashlib
import threading
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from pipeline.config import PREDICTION_THRESHOLD
from pipeline.predict import classify_risk
from pipeline.scoring import add_alert_priority


class DataUnavailableError(RuntimeError):
    """Raised when the predictions file does not exist yet."""


def detection_id(row):
    """Stable ID from acquisition time and position (same input -> same ID across runs)."""
    key = f"{row['acq_date']}|{row.get('acq_time', '')}|{row['latitude']:.5f}|{row['longitude']:.5f}"
    return "FIRMS-" + hashlib.sha1(key.encode()).hexdigest()[:10].upper()


def prepare(df):
    """Normalise a predictions frame: compatible columns, priority, IDs, timestamps, ordering."""
    df = df.copy()

    # Older files used current_frp; the pipeline uses frp. Expose both.
    if "frp" in df.columns and "current_frp" not in df.columns:
        df["current_frp"] = df["frp"]
    elif "current_frp" in df.columns and "frp" not in df.columns:
        df["frp"] = df["current_frp"]

    if "probability_industrial" in df.columns:
        if "prediction" not in df.columns:
            df["prediction"] = (df["probability_industrial"] >= PREDICTION_THRESHOLD).astype(int)
        if "risk_level" not in df.columns:
            df["risk_level"] = df["probability_industrial"].astype(float).apply(classify_risk)
        if "alert_priority" not in df.columns:
            df = add_alert_priority(df)

    if "acq_date" in df.columns:
        df["acq_date"] = pd.to_datetime(df["acq_date"], errors="coerce").dt.strftime("%Y-%m-%d")

    # acq_time is HHMM in UTC (e.g. 921 -> 09:21)
    if "acq_time" in df.columns and "acq_date" in df.columns:
        hhmm = pd.to_numeric(df["acq_time"], errors="coerce").fillna(0).astype(int)
        df["detected_at"] = (
            df["acq_date"]
            + "T"
            + (hhmm // 100).astype(str).str.zfill(2)
            + ":"
            + (hhmm % 100).astype(str).str.zfill(2)
            + ":00Z"
        )
    elif "acq_date" in df.columns:
        df["detected_at"] = df["acq_date"] + "T00:00:00Z"

    if df.empty:
        df.insert(0, "id", pd.Series(dtype=str))
        return df.reset_index(drop=True)

    df.insert(0, "id", df.apply(detection_id, axis=1))
    df = df.drop_duplicates(subset="id")
    sort_column = "detected_at" if "detected_at" in df.columns else "id"
    return df.sort_values(sort_column, ascending=False, kind="stable").reset_index(drop=True)


def to_records(df):
    """DataFrame -> JSON-safe records (NaN/inf -> None, numpy scalars -> Python)."""
    clean = df.replace([np.inf, -np.inf], np.nan).astype(object)
    clean = clean.where(pd.notnull(clean), None)
    return clean.to_dict(orient="records")


class DetectionRepository:
    def __init__(self, path):
        self.path = path
        self._lock = threading.Lock()
        self._mtime = None
        self._frame = None

    def available(self):
        return self.path.exists()

    def updated_at(self):
        if not self.available():
            return None
        return datetime.fromtimestamp(self.path.stat().st_mtime, tz=timezone.utc)

    def frame(self):
        if not self.available():
            raise DataUnavailableError("Prediction data is not available yet. Run `python -m pipeline`.")

        mtime = self.path.stat().st_mtime
        with self._lock:
            if self._mtime != mtime:
                self._frame = prepare(pd.read_csv(self.path))
                self._mtime = mtime
            return self._frame
