"""Model card: metadata, feature importances and (when available) evaluation metrics."""

import json
from functools import lru_cache

import joblib

from pipeline.scoring import PRIORITY_BANDS, WEIGHTS


@lru_cache(maxsize=4)
def _describe_model(model_path, mtime):
    model = joblib.load(model_path)
    features = [str(f) for f in getattr(model, "feature_names_in_", [])]
    importances = getattr(model, "feature_importances_", None)
    ranked = (
        sorted(
            ({"feature": f, "importance": round(float(i), 4)} for f, i in zip(features, importances, strict=True)),
            key=lambda item: -item["importance"],
        )
        if importances is not None
        else []
    )
    params = model.get_params() if hasattr(model, "get_params") else {}
    return {
        "algorithm": type(model).__name__,
        "n_estimators": params.get("n_estimators"),
        "max_depth": params.get("max_depth"),
        "class_weight": params.get("class_weight"),
        "features": features,
        "feature_importances": ranked,
    }


def model_card(settings):
    card = {"model": None, "metrics": None}

    if settings.model_file.exists():
        card["model"] = _describe_model(str(settings.model_file), settings.model_file.stat().st_mtime)

    if settings.metrics_file.exists():
        card["metrics"] = json.loads(settings.metrics_file.read_text(encoding="utf-8"))

    card["alert_priority"] = {
        "formula": "100 x non_routine x (0.25 novelty + 0.35 intensity + 0.40 hazard)",
        "weights": WEIGHTS,
        "bands": [{"band": band, "min_score": lower} for lower, band in PRIORITY_BANDS],
    }
    return card
