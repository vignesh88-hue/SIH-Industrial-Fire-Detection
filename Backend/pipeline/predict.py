"""Stage 4: score detections with the industrial-source classifiers."""

import joblib
import pandas as pd

from .config import (
    HIGH_RISK_THRESHOLD,
    MODEL_FILE,
    MODERATE_RISK_THRESHOLD,
    OSM_BLIND_MODEL_FILE,
    OSM_COLUMNS,
    PREDICTION_THRESHOLD,
)

OUTPUT_COLUMNS = (
    "probability_industrial",
    "probability_industrial_osm_blind",
    "probability_source",
    "prediction",
    "risk_level",
)


def classify_risk(probability):
    """Band for the industrial-source probability (kept for backwards compatibility)."""
    if probability >= HIGH_RISK_THRESHOLD:
        return "High"
    if probability >= MODERATE_RISK_THRESHOLD:
        return "Moderate"
    return "Low"


def add_derived_features(df):
    """Columns the models need that the pipeline does not store."""
    df = df.copy()
    daynight = df["daynight"] if "daynight" in df.columns else pd.Series("D", index=df.index)
    df["is_night"] = (daynight == "N").astype(int)
    return df


def load_model(model_file=MODEL_FILE):
    return joblib.load(model_file)


def load_osm_blind_model(model_file=OSM_BLIND_MODEL_FILE):
    return joblib.load(model_file) if model_file.exists() else None


def _probability(model, df):
    feature_names = list(model.feature_names_in_)
    missing = [c for c in feature_names if c not in df.columns]
    if missing:
        raise ValueError(f"Feature columns missing for the model: {missing}")
    positive = list(model.classes_).index(1)
    return model.predict_proba(df[feature_names].astype(float))[:, positive]


def predict(features, model=None, osm_blind_model=None):
    """
    Add industrial-source probabilities.

    The context model is used by default. For detections whose OpenStreetMap
    features are unavailable, the OSM-blind model (if present) is used instead,
    because the context model would otherwise read "no data" as "no industry".
    """
    model = model if model is not None else load_model()
    if osm_blind_model is None:
        osm_blind_model = load_osm_blind_model()

    result = features.copy()
    if result.empty:
        for column in OUTPUT_COLUMNS:
            result[column] = pd.Series(dtype=object)
        return result

    data = add_derived_features(result)
    probability = pd.Series(_probability(model, data), index=result.index)
    source = pd.Series("context", index=result.index)

    if osm_blind_model is not None:
        blind = pd.Series(_probability(osm_blind_model, data), index=result.index)
        result["probability_industrial_osm_blind"] = blind
        osm_missing = data[[c for c in OSM_COLUMNS if c in data.columns]].isna().all(axis=1)
        if "osm_data_available" in data.columns:
            osm_missing |= data["osm_data_available"].fillna(1).astype(int) == 0
        probability = probability.where(~osm_missing, blind)
        source = source.where(~osm_missing, "osm_blind")
    else:
        result["probability_industrial_osm_blind"] = float("nan")

    result["probability_industrial"] = probability
    result["probability_source"] = source
    result["prediction"] = (probability >= PREDICTION_THRESHOLD).astype(int)
    result["risk_level"] = probability.apply(classify_risk)
    return result
