"""Stage 4: score detections with the industrial-source classifier."""

import joblib
import pandas as pd

from .config import HIGH_RISK_THRESHOLD, MODEL_FILE, MODERATE_RISK_THRESHOLD, PREDICTION_THRESHOLD

OUTPUT_COLUMNS = ("probability_industrial", "prediction", "risk_level")


def classify_risk(probability):
    """Band for the industrial-source probability (kept for backwards compatibility)."""
    if probability >= HIGH_RISK_THRESHOLD:
        return "High"
    if probability >= MODERATE_RISK_THRESHOLD:
        return "Moderate"
    return "Low"


def load_model(model_file=MODEL_FILE):
    return joblib.load(model_file)


def predict(features, model=None, model_file=MODEL_FILE):
    model = model if model is not None else load_model(model_file)
    result = features.copy()

    if result.empty:
        for column in OUTPUT_COLUMNS:
            result[column] = pd.Series(dtype=object)
        return result

    feature_names = list(model.feature_names_in_)
    missing = [c for c in feature_names if c not in result.columns]
    if missing:
        raise ValueError(f"Feature columns missing for the model: {missing}")

    X = result[feature_names].astype(float)
    positive = list(model.classes_).index(1)
    result["probability_industrial"] = model.predict_proba(X)[:, positive]
    result["prediction"] = (result["probability_industrial"] >= PREDICTION_THRESHOLD).astype(int)
    result["risk_level"] = result["probability_industrial"].apply(classify_risk)
    return result
