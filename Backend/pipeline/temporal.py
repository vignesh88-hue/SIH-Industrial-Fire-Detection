"""Stage 2: temporal persistence features."""

import numpy as np
import pandas as pd
from sklearn.neighbors import BallTree

from .config import EARTH_RADIUS_KM, RECENT_WINDOW_DAYS, TEMPORAL_RADIUS_KM, TEMPORAL_WINDOW_DAYS

TEMPORAL_COLUMNS = [
    "active_days_30d",
    "active_day_ratio_30d",
    "total_detections_30d",
    "max_frp_30d",
    "mean_frp_30d",
    "recent_active_days_7d",
    "recent_detections_7d",
    "recent_mean_frp_7d",
]


def _empty_row():
    return {
        "active_days_30d": 0,
        "active_day_ratio_30d": 0.0,
        "total_detections_30d": 0,
        "max_frp_30d": 0.0,
        "mean_frp_30d": 0.0,
        "recent_active_days_7d": 0,
        "recent_detections_7d": 0,
        "recent_mean_frp_7d": 0.0,
    }


def compute_temporal_features(targets, history, radius_km=TEMPORAL_RADIUS_KM):
    """
    Persistence features for each target detection, computed from `history`
    detections within `radius_km` on the detection date and the previous
    29 days (the definition the current model was trained with: it includes
    the detection itself and other detections on the same date).
    """
    if targets.empty:
        return pd.DataFrame(columns=TEMPORAL_COLUMNS)
    if history.empty:
        return pd.DataFrame([_empty_row() for _ in range(len(targets))])

    hist_dates = pd.to_datetime(history["acq_date"]).values.astype("datetime64[D]")
    hist_frp = history["frp"].to_numpy(dtype=float)
    tree = BallTree(np.radians(history[["latitude", "longitude"]].to_numpy()), metric="haversine")

    target_coords = np.radians(targets[["latitude", "longitude"]].to_numpy())
    neighbours = tree.query_radius(target_coords, r=radius_km / EARTH_RADIUS_KM)
    target_dates = pd.to_datetime(targets["acq_date"]).values.astype("datetime64[D]")

    rows = []
    for idx, date in zip(neighbours, target_dates, strict=True):
        dates = hist_dates[idx]
        in_window = (dates >= date - np.timedelta64(TEMPORAL_WINDOW_DAYS - 1, "D")) & (dates <= date)
        if not in_window.any():
            rows.append(_empty_row())
            continue

        window_dates = dates[in_window]
        window_frp = hist_frp[idx][in_window]
        recent = window_dates >= date - np.timedelta64(RECENT_WINDOW_DAYS - 1, "D")
        active_days = len(np.unique(window_dates))

        rows.append(
            {
                "active_days_30d": active_days,
                "active_day_ratio_30d": active_days / float(TEMPORAL_WINDOW_DAYS),
                "total_detections_30d": int(in_window.sum()),
                "max_frp_30d": float(window_frp.max()),
                "mean_frp_30d": float(window_frp.mean()),
                "recent_active_days_7d": len(np.unique(window_dates[recent])),
                "recent_detections_7d": int(recent.sum()),
                "recent_mean_frp_7d": float(window_frp[recent].mean()) if recent.any() else 0.0,
            }
        )

    return pd.DataFrame(rows, columns=TEMPORAL_COLUMNS)
