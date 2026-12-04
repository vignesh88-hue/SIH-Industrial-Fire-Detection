"""
SIH Industrial Fire Detection API.

Serves the predictions written by Backend/pipeline.py
(Backend/data/predictions_final.csv). The file is re-read automatically
whenever the pipeline replaces it.
"""

import hashlib
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware


# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

DATA_FILE = Path(
    os.getenv(
        "PREDICTIONS_FILE",
        BASE_DIR.parent.parent / "Backend" / "data" / "predictions_final.csv",
    )
)

# Must match Backend/pipeline.py (used only if a file lacks these columns).
PREDICTION_THRESHOLD = 0.50
HIGH_RISK_THRESHOLD = 0.70
MODERATE_RISK_THRESHOLD = 0.40
RISK_LEVELS = ("High", "Moderate", "Low")

DEFAULT_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "https://sih-industrial-fire-detection-frontend.onrender.com",
]
EXTRA_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]


# ============================================================
# APP
# ============================================================

app = FastAPI(title="SIH Industrial Fire Detection API", version="1.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=DEFAULT_ORIGINS + EXTRA_ORIGINS,
    allow_methods=["GET"],
    allow_headers=["*"],
    expose_headers=["X-Total-Count"],
)


# ============================================================
# DATA LOADING (cached, reloaded when the file changes)
# ============================================================

_cache = {"mtime": None, "df": None}
_cache_lock = threading.Lock()


def classify_risk(probability):
    if probability >= HIGH_RISK_THRESHOLD:
        return "High"
    if probability >= MODERATE_RISK_THRESHOLD:
        return "Moderate"
    return "Low"


def detection_id(row):
    """Stable ID from acquisition time and position (same input -> same ID across runs)."""
    key = f"{row['acq_date']}|{row.get('acq_time', '')}|{row['latitude']:.5f}|{row['longitude']:.5f}"
    return "FIRMS-" + hashlib.sha1(key.encode()).hexdigest()[:10].upper()


def prepare(df):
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

    if "acq_date" in df.columns:
        df["acq_date"] = pd.to_datetime(df["acq_date"], errors="coerce").dt.strftime("%Y-%m-%d")

    # acq_time is HHMM in UTC (e.g. 921 -> 09:21)
    if "acq_time" in df.columns and "acq_date" in df.columns:
        hhmm = pd.to_numeric(df["acq_time"], errors="coerce").fillna(0).astype(int)
        df["detected_at"] = (
            df["acq_date"] + "T"
            + (hhmm // 100).astype(str).str.zfill(2) + ":"
            + (hhmm % 100).astype(str).str.zfill(2) + ":00Z"
        )
    elif "acq_date" in df.columns:
        df["detected_at"] = df["acq_date"] + "T00:00:00Z"

    if not df.empty:
        df.insert(0, "id", df.apply(detection_id, axis=1))
        df = df.drop_duplicates(subset="id")
        sort_column = "detected_at" if "detected_at" in df.columns else "id"
        df = df.sort_values(sort_column, ascending=False, kind="stable")
    else:
        df.insert(0, "id", pd.Series(dtype=str))

    return df.reset_index(drop=True)


def load_data():
    if not DATA_FILE.exists():
        raise HTTPException(
            status_code=503,
            detail="Prediction data is not available yet. Run Backend/pipeline.py.",
        )

    mtime = DATA_FILE.stat().st_mtime
    with _cache_lock:
        if _cache["mtime"] != mtime:
            _cache["df"] = prepare(pd.read_csv(DATA_FILE))
            _cache["mtime"] = mtime
        return _cache["df"]


def to_records(df):
    """DataFrame -> JSON-safe records (NaN/inf -> None)."""
    clean = df.replace([np.inf, -np.inf], np.nan).astype(object)
    clean = clean.where(pd.notnull(clean), None)
    return clean.to_dict(orient="records")


# ============================================================
# ENDPOINTS
# ============================================================

@app.get("/")
def root():
    return {"status": "online", "service": "SIH Industrial Fire Detection API"}


@app.get("/health")
def health():
    """Service status plus freshness of the prediction data."""
    if not DATA_FILE.exists():
        return {"status": "no_data", "detections": 0}

    df = load_data()
    updated = datetime.fromtimestamp(DATA_FILE.stat().st_mtime, tz=timezone.utc)
    dates = df["acq_date"].dropna() if "acq_date" in df.columns else pd.Series(dtype=str)

    return {
        "status": "ok",
        "detections": int(len(df)),
        "data_updated_at": updated.isoformat(),
        "data_age_hours": round((datetime.now(timezone.utc) - updated).total_seconds() / 3600, 2),
        "first_date": dates.min() if not dates.empty else None,
        "last_date": dates.max() if not dates.empty else None,
    }


@app.get("/api/detections")
def get_detections(
    response: Response,
    risk: Optional[List[str]] = Query(None, description="Risk level(s): High, Moderate, Low"),
    industrial: Optional[bool] = Query(None, description="Filter by model prediction"),
    start: Optional[str] = Query(None, description="First acquisition date (YYYY-MM-DD)"),
    end: Optional[str] = Query(None, description="Last acquisition date (YYYY-MM-DD)"),
    limit: Optional[int] = Query(None, ge=1, le=10000),
    offset: int = Query(0, ge=0),
):
    """Detections, newest first. Total matches (before paging) is in the X-Total-Count header."""
    df = load_data()

    if risk:
        invalid = [r for r in risk if r not in RISK_LEVELS]
        if invalid:
            raise HTTPException(422, f"Unknown risk level(s): {invalid}")
        df = df[df["risk_level"].isin(risk)]
    if industrial is not None and "prediction" in df.columns:
        df = df[df["prediction"] == int(industrial)]
    if start:
        df = df[df["acq_date"] >= start]
    if end:
        df = df[df["acq_date"] <= end]

    response.headers["X-Total-Count"] = str(len(df))
    df = df.iloc[offset: offset + limit if limit else None]
    return to_records(df)


@app.get("/api/detections/{detection_id}")
def get_detection(detection_id: str):
    df = load_data()
    match = df[df["id"] == detection_id]
    if match.empty:
        raise HTTPException(404, "Detection not found")
    return to_records(match)[0]


@app.get("/api/summary")
def get_summary():
    df = load_data()
    counts = df["risk_level"].value_counts() if "risk_level" in df.columns else pd.Series(dtype=int)
    frp = df["frp"].dropna() if "frp" in df.columns else pd.Series(dtype=float)

    return {
        "total": int(len(df)),
        "high": int(counts.get("High", 0)),
        "moderate": int(counts.get("Moderate", 0)),
        "low": int(counts.get("Low", 0)),
        "industrial": int(df["prediction"].sum()) if "prediction" in df.columns else 0,
        "max_frp": float(frp.max()) if not frp.empty else 0.0,
        "avg_frp": float(frp.mean()) if not frp.empty else 0.0,
    }
