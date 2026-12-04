"""
Train the industrial-source classifiers and write an evaluation report.

    python -m pipeline.train                 # uses data/final_features.csv
    python -m pipeline.train --features path/to/features.csv

Two Random Forests are trained on weak labels (see labels.py):

  context    satellite + persistence + OpenStreetMap features. This is the
             production model; it reproduces the labelling rule on clear-cut
             cases and gives calibrated probabilities for ambiguous ones.
  osm_blind  satellite intensity only (no OpenStreetMap, no day counts).
             Used when OSM data is unavailable for a detection, and shows how
             far the thermal signature alone can identify industrial sources.

Evaluation uses spatial cross-validation (GroupKFold over 0.1-degree grid
cells) so a model is always tested on areas it never saw. Latitude and
longitude are deliberately excluded from all models to avoid memorising
locations.
"""

import argparse
import json
import logging
from datetime import datetime, timezone

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import GroupKFold

from . import config
from .labels import weak_labels
from .predict import add_derived_features

log = logging.getLogger("pipeline.train")

RADIOMETRIC = ["frp", "bright_ti4", "bright_ti5", "is_night"]
FRP_HISTORY = ["max_frp_30d", "mean_frp_30d", "recent_mean_frp_7d"]
PERSISTENCE = [
    "active_days_30d",
    "active_day_ratio_30d",
    "total_detections_30d",
    "recent_active_days_7d",
    "recent_detections_7d",
]

CONTEXT_FEATURES = RADIOMETRIC + FRP_HISTORY + PERSISTENCE + config.OSM_COLUMNS
OSM_BLIND_FEATURES = RADIOMETRIC + FRP_HISTORY

ABLATIONS = [
    ("Single satellite pass (FRP, brightness, day/night)", RADIOMETRIC),
    ("+ 30-day FRP history (OSM-blind model)", OSM_BLIND_FEATURES),
    ("+ persistence counts", OSM_BLIND_FEATURES + PERSISTENCE),
    ("+ OpenStreetMap context (production model)", CONTEXT_FEATURES),
]

GRID_DEG = 0.1
N_FOLDS = 5
RANDOM_STATE = 42


def make_model():
    return RandomForestClassifier(
        n_estimators=300,
        max_depth=6,
        min_samples_leaf=2,
        class_weight="balanced",
        random_state=RANDOM_STATE,
        n_jobs=-1,
    )


def spatial_groups(df):
    return (np.floor(df["latitude"] / GRID_DEG) * 10000 + np.floor(df["longitude"] / GRID_DEG)).astype(int)


def classification_metrics(y, probability, threshold=0.5):
    predicted = (probability >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, predicted, labels=[0, 1]).ravel()
    return {
        "roc_auc": round(float(roc_auc_score(y, probability)), 3),
        "f1": round(float(f1_score(y, predicted, zero_division=0)), 3),
        "precision": round(float(precision_score(y, predicted, zero_division=0)), 3),
        "recall": round(float(recall_score(y, predicted, zero_division=0)), 3),
        "accuracy": round(float(accuracy_score(y, predicted)), 3),
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }


def cross_validated_probabilities(X, y, groups):
    probability = np.zeros(len(y))
    n_splits = min(N_FOLDS, groups.nunique())
    for train_idx, test_idx in GroupKFold(n_splits=n_splits).split(X, y, groups):
        model = make_model().fit(X.iloc[train_idx], y.iloc[train_idx])
        probability[test_idx] = model.predict_proba(X.iloc[test_idx])[:, list(model.classes_).index(1)]
    return probability


def importances(model, features):
    ranked = sorted(zip(features, model.feature_importances_, strict=True), key=lambda item: -item[1])
    return [{"feature": f, "importance": round(float(i), 4)} for f, i in ranked]


def train(features_df):
    df = add_derived_features(features_df)
    labels = weak_labels(df)
    labelled = df[labels.notna()].reset_index(drop=True)
    y = labels[labels.notna()].astype(int).reset_index(drop=True)
    groups = spatial_groups(labelled)

    if y.nunique() < 2:
        raise ValueError("Weak labels contain only one class; cannot train.")

    log.info("Labelled %d of %d detections (%d industrial, %d not).", len(y), len(df), y.sum(), (y == 0).sum())

    ablation = []
    for name, features in ABLATIONS:
        probability = cross_validated_probabilities(labelled[features].astype(float), y, groups)
        ablation.append({"name": name, "features": features, **classification_metrics(y, probability)})
        log.info("  %-55s AUC %.3f", name, ablation[-1]["roc_auc"])

    frp_baseline = round(float(roc_auc_score(y, labelled["frp"])), 3)

    models = {}
    report_models = {}
    for key, features in (("context", CONTEXT_FEATURES), ("osm_blind", OSM_BLIND_FEATURES)):
        model = make_model().fit(labelled[features].astype(float), y)
        models[key] = model
        report_models[key] = {"features": features, "feature_importances": importances(model, features)}

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sklearn_version": sklearn.__version__,
        "samples": {
            "total": int(len(df)),
            "labelled": int(len(y)),
            "industrial": int(y.sum()),
            "non_industrial": int((y == 0).sum()),
            "abstained": int(labels.isna().sum()),
            "spatial_groups": int(groups.nunique()),
        },
        "labels": {
            "method": "weak supervision (rule over persistence and OpenStreetMap context)",
            "rule": "industrial: industrial land use <= 2 km AND >= 7 active days in 30 AND >= 3 in 7; "
            "non-industrial: <= 2 active days in 30, 1 in 7, no hazardous infrastructure nearby "
            "and no industrial land use within 1 km; otherwise abstain",
        },
        "validation": f"Spatial {min(N_FOLDS, groups.nunique())}-fold GroupKFold over {GRID_DEG} degree grid cells",
        "baselines": {"frp_only_roc_auc": frp_baseline},
        "ablation": ablation,
        "models": report_models,
        "notes": [
            "Metrics measure agreement with the weak labels on held-out areas, not with confirmed incidents.",
            "Models that see the persistence counts reproduce the rule on clear-cut cases (by construction); "
            "their value is calibrated probabilities for the ambiguous detections the rule abstains on.",
            "The OSM-blind model shows how well thermal intensity history alone identifies industrial "
            "sources, which matters where OpenStreetMap coverage is missing.",
        ],
    }
    return models, report


def save(models, report):
    config.MODEL_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(models["context"], config.MODEL_FILE)
    joblib.dump(models["osm_blind"], config.OSM_BLIND_MODEL_FILE)
    config.METRICS_FILE.write_text(json.dumps(report, indent=2), encoding="utf-8")
    log.info("Saved %s, %s and %s", config.MODEL_FILE.name, config.OSM_BLIND_MODEL_FILE.name, config.METRICS_FILE.name)


def main(argv=None):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(prog="python -m pipeline.train", description=__doc__.split("\n\n")[0])
    parser.add_argument("--features", default=str(config.FINAL_FEATURES_FILE), help="Feature CSV from the pipeline")
    args = parser.parse_args(argv)

    models, report = train(pd.read_csv(args.features))
    save(models, report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
