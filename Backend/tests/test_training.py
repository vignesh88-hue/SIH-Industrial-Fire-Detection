import numpy as np
import pandas as pd

from pipeline import train
from pipeline.labels import weak_labels

from .conftest import FIXTURES


def test_rule_reproduces_original_training_labels():
    legacy = pd.read_csv(FIXTURES / "legacy_labelled_detections.csv")
    labels = weak_labels(legacy)
    expected = legacy["label"]
    assert (labels.isna() == expected.isna()).all()
    assert (labels[expected.notna()] == expected[expected.notna()]).all()
    assert labels.value_counts().to_dict() == {1.0: 212, 0.0: 47}


def test_training_report(saved_features):
    models, report = train.train(saved_features)

    assert set(models) == {"context", "osm_blind"}
    assert report["samples"]["labelled"] + report["samples"]["abstained"] == len(saved_features)
    assert [a["name"] for a in report["ablation"]][-1].endswith("(production model)")
    assert all(0 <= a["roc_auc"] <= 1 for a in report["ablation"])
    for model, key in ((models["context"], "context"), (models["osm_blind"], "osm_blind")):
        assert list(model.feature_names_in_) == report["models"][key]["features"]


def test_osm_blind_model_beats_single_pass(saved_features):
    _, report = train.train(saved_features)
    auc = {a["name"]: a["roc_auc"] for a in report["ablation"]}
    single, blind = list(auc.values())[:2]
    assert blind > single + 0.2


def test_spatial_groups_are_grid_cells():
    df = pd.DataFrame({"latitude": [21.01, 21.09, 21.11], "longitude": [72.0, 72.0, 72.0]})
    groups = train.spatial_groups(df)
    assert groups.iloc[0] == groups.iloc[1] != groups.iloc[2]
    assert np.issubdtype(groups.dtype, np.integer)
