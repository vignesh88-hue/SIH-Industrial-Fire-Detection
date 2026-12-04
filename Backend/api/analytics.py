"""Aggregations served by the API (summary, sites, daily statistics)."""

import numpy as np
import pandas as pd

from pipeline.scoring import PRIORITY_BANDS

BANDS = [band for _, band in PRIORITY_BANDS]
SITE_GRID_DEG = 0.02  # ~2 km


def _num(series):
    return pd.to_numeric(series, errors="coerce")


def summary(df):
    bands = df["priority_band"].value_counts() if "priority_band" in df.columns else pd.Series(dtype=int)
    risks = df["risk_level"].value_counts() if "risk_level" in df.columns else pd.Series(dtype=int)
    frp = _num(df["frp"]).dropna() if "frp" in df.columns else pd.Series(dtype=float)
    industrial = int(df["prediction"].sum()) if "prediction" in df.columns else 0

    return {
        "total": int(len(df)),
        "industrial": industrial,
        "non_industrial": int(len(df)) - industrial,
        "priority": {band: int(bands.get(band, 0)) for band in BANDS},
        "high": int(risks.get("High", 0)),
        "moderate": int(risks.get("Moderate", 0)),
        "low": int(risks.get("Low", 0)),
        "max_frp": float(frp.max()) if not frp.empty else 0.0,
        "avg_frp": float(frp.mean()) if not frp.empty else 0.0,
        "first_date": df["acq_date"].min() if len(df) else None,
        "last_date": df["acq_date"].max() if len(df) else None,
    }


def sites(df, industrial_only=True):
    """Group detections into ~2 km sites (grid cells), largest first."""
    if df.empty:
        return []
    data = df[df["prediction"] == 1] if industrial_only and "prediction" in df.columns else df
    if data.empty:
        return []

    data = data.assign(
        _gi=np.round(data["latitude"] / SITE_GRID_DEG).astype(int),
        _gj=np.round(data["longitude"] / SITE_GRID_DEG).astype(int),
    )

    result = []
    for (gi, gj), group in data.groupby(["_gi", "_gj"]):
        latest = group.sort_values("detected_at").iloc[-1]
        nearest = _num(group.get("nearest_industrial_km", pd.Series(dtype=float))).dropna()
        tanks = _num(group.get("storage_tank_count_2km", pd.Series(dtype=float))).fillna(0)
        result.append(
            {
                "id": f"SITE-{gi}-{gj}",
                "latitude": float(group["latitude"].mean()),
                "longitude": float(group["longitude"].mean()),
                "detections": int(len(group)),
                "active_days_30d": int(_num(group["active_days_30d"]).max()),
                "mean_frp": float(_num(group["frp"]).mean()),
                "max_frp": float(_num(group["frp"]).max()),
                "mean_probability_industrial": float(_num(group["probability_industrial"]).mean()),
                "max_alert_priority": float(_num(group["alert_priority"]).max()),
                "nearest_industrial_km": float(nearest.min()) if not nearest.empty else None,
                "storage_tank_count_2km": int(tanks.max()) if not tanks.empty else 0,
                "first_seen": str(group["detected_at"].min()),
                "last_seen": str(latest["detected_at"]),
                "latest_detection_id": str(latest["id"]),
            }
        )

    return sorted(result, key=lambda s: (-s["detections"], s["id"]))


def daily(df):
    """Per-day counts: total, industrial / other, and per priority band."""
    if df.empty:
        return []

    rows = []
    for date, group in df.groupby("acq_date"):
        bands = group["priority_band"].value_counts()
        industrial = int(group["prediction"].sum())
        rows.append(
            {
                "date": date,
                "total": int(len(group)),
                "industrial": industrial,
                "non_industrial": int(len(group)) - industrial,
                "priority": {band: int(bands.get(band, 0)) for band in BANDS},
                "max_frp": float(_num(group["frp"]).max()),
            }
        )
    return sorted(rows, key=lambda r: r["date"])
