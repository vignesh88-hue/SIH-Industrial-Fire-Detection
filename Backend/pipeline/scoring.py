"""
Alert priority scoring.

The classifier answers "is this a routine industrial / persistent source?".
Operators need a different answer: "which detections need attention first?".
`alert_priority` (0-100) is built from four explainable factors, each in [0, 1]:

    non_routine  1 - P(industrial) x persistence
                 A detection is only "routine" if it looks industrial AND the
                 same spot has been burning on many days (e.g. a gas flare).
    novelty      How new the fire is at this location (few active days in 30).
    intensity    Fire radiative power on a log scale (50 MW or more -> 1).
    hazard       Proximity to hazardous infrastructure: storage tanks,
                 power plants and chimneys within 2 km.

    alert_priority = 100 x non_routine x (0.25 novelty + 0.35 intensity + 0.40 hazard)

`non_routine` acts as a gate: a recognised routine source is suppressed no
matter how hot it is. Among the rest, hazard and intensity dominate, so a new
fire next to a tank farm ranks above an isolated, small field burn.

This module depends only on numpy/pandas so the API can reuse it.
"""

import numpy as np
import pandas as pd

# Weights of the urgency factors (sum to 1); non_routine multiplies the total.
WEIGHTS = {
    "novelty": 0.25,
    "intensity": 0.35,
    "hazard": 0.40,
}

ROUTINE_PERSISTENCE_DAYS = 7  # active on >= 7 of the last 30 days -> fully persistent
INTENSITY_SATURATION_MW = 50.0
HAZARD_RADIUS_KM = 2.0
HAZARD_TANK_SATURATION = 10

# (lower bound, band), checked from the top.
PRIORITY_BANDS = [
    (65, "Critical"),
    (45, "High"),
    (25, "Watch"),
    (0, "Routine"),
]

FACTOR_COLUMNS = ["priority_non_routine", *(f"priority_{name}" for name in WEIGHTS)]


def _col(df, name, default=0.0):
    if name in df.columns:
        return pd.to_numeric(df[name], errors="coerce")
    return pd.Series(default, index=df.index, dtype=float)


def _proximity(distance_km):
    """1 at the source, falling linearly to 0 at HAZARD_RADIUS_KM; NaN (unknown) -> 0."""
    return (1 - distance_km / HAZARD_RADIUS_KM).clip(0, 1).fillna(0)


def priority_band(score):
    for lower, band in PRIORITY_BANDS:
        if score >= lower:
            return band
    return PRIORITY_BANDS[-1][1]


def compute_priority_factors(df):
    """Return a DataFrame with one [0, 1] column per factor."""
    probability = _col(df, "probability_industrial").fillna(0).clip(0, 1)
    active_days = _col(df, "active_days_30d").fillna(0)
    frp = _col(df, "frp", np.nan)
    if frp.isna().all() and "current_frp" in df.columns:
        frp = _col(df, "current_frp")
    frp = frp.fillna(0).clip(lower=0)

    persistence = (active_days / ROUTINE_PERSISTENCE_DAYS).clip(0, 1)
    # active_days counts the detection's own day, so a first-time fire has 1 active day.
    novelty = (1 - (active_days - 1).clip(lower=0) / 29).clip(0, 1)
    intensity = (np.log1p(frp) / np.log1p(INTENSITY_SATURATION_MW)).clip(0, 1)

    tank_count = (_col(df, "storage_tank_count_2km").fillna(0) / HAZARD_TANK_SATURATION).clip(0, 1)
    hazard = pd.concat(
        [
            _proximity(_col(df, "nearest_storage_tank_km", np.nan)),
            _proximity(_col(df, "nearest_power_plant_km", np.nan)),
            _proximity(_col(df, "nearest_chimney_km", np.nan)),
            tank_count,
        ],
        axis=1,
    ).max(axis=1)

    return pd.DataFrame(
        {
            "priority_non_routine": 1 - probability * persistence,
            "priority_novelty": novelty,
            "priority_intensity": intensity,
            "priority_hazard": hazard,
        },
        index=df.index,
    )


def add_alert_priority(df):
    """Return a copy of `df` with factor columns, `alert_priority` (0-100) and `priority_band`."""
    result = df.copy()
    if result.empty:
        for column in [*FACTOR_COLUMNS, "alert_priority", "priority_band"]:
            result[column] = pd.Series(dtype=object)
        return result

    factors = compute_priority_factors(result)
    urgency = sum(factors[f"priority_{name}"] * weight for name, weight in WEIGHTS.items())
    score = 100 * factors["priority_non_routine"] * urgency

    for column in FACTOR_COLUMNS:
        result[column] = factors[column].round(4)
    result["alert_priority"] = score.round(1)
    result["priority_band"] = result["alert_priority"].apply(priority_band)
    return result
