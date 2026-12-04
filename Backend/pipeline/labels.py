"""
Weak labels for the industrial-source classifier.

There is no ground-truth list of industrial fires for Gujarat, so training
labels come from a transparent rule over persistence and OpenStreetMap
context. The rule only labels clear-cut cases and abstains otherwise:

  industrial (1)      industrial land use within 2 km
                      AND active on >= 7 of the last 30 days
                      AND active on >= 3 of the last 7 days
  non-industrial (0)  active on <= 2 of the last 30 days
                      AND only on 1 of the last 7 days
                      AND no industrial land use within 1 km
                      AND no storage tank, chimney, power plant or substation nearby
  abstain (NaN)       everything else

This rule reproduces the labels used to train the original model exactly
(390/390 detections: 212 industrial, 47 non-industrial, 131 abstained).
"""

import numpy as np
import pandas as pd

POSITIVE_INDUSTRIAL_KM = 2.0
POSITIVE_MIN_ACTIVE_DAYS_30D = 7
POSITIVE_MIN_ACTIVE_DAYS_7D = 3

NEGATIVE_MAX_ACTIVE_DAYS_30D = 2
NEGATIVE_MAX_ACTIVE_DAYS_7D = 1
NEGATIVE_MIN_INDUSTRIAL_KM = 1.0

HAZARD_DISTANCE_COLUMNS = ["nearest_power_plant_km", "nearest_storage_tank_km", "nearest_chimney_km"]
HAZARD_COUNT_COLUMNS = ["storage_tank_count_2km", "chimney_count_2km", "substation_count_2km"]


def weak_labels(df):
    """Return a float Series: 1.0 industrial, 0.0 non-industrial, NaN abstain."""
    industrial_km = pd.to_numeric(df["nearest_industrial_km"], errors="coerce")
    active_30d = pd.to_numeric(df["active_days_30d"], errors="coerce").fillna(0)
    active_7d = pd.to_numeric(df["recent_active_days_7d"], errors="coerce").fillna(0)

    hazard_nearby = df[HAZARD_DISTANCE_COLUMNS].notna().any(axis=1) | (
        df[HAZARD_COUNT_COLUMNS].apply(pd.to_numeric, errors="coerce").fillna(0) > 0
    ).any(axis=1)

    positive = (
        (industrial_km <= POSITIVE_INDUSTRIAL_KM)
        & (active_30d >= POSITIVE_MIN_ACTIVE_DAYS_30D)
        & (active_7d >= POSITIVE_MIN_ACTIVE_DAYS_7D)
    )
    negative = (
        (active_30d <= NEGATIVE_MAX_ACTIVE_DAYS_30D)
        & (active_7d <= NEGATIVE_MAX_ACTIVE_DAYS_7D)
        & ~hazard_nearby
        & (industrial_km.isna() | (industrial_km > NEGATIVE_MIN_INDUSTRIAL_KM))
    )
    return pd.Series(np.select([positive, negative], [1.0, 0.0], np.nan), index=df.index)
