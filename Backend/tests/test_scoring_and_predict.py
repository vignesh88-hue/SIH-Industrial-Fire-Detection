import numpy as np
import pandas as pd
import pytest

from pipeline.predict import classify_risk, load_model, predict
from pipeline.scoring import add_alert_priority, priority_band

from .conftest import MODEL_FILE, detection

PREDICTION_COLUMNS = ["probability_industrial", "prediction", "risk_level"]


def scored(**overrides):
    base = {
        "probability_industrial": 0.05,
        "active_days_30d": 1,
        "frp": 5.0,
        "nearest_storage_tank_km": np.nan,
        "nearest_power_plant_km": np.nan,
        "nearest_chimney_km": np.nan,
        "storage_tank_count_2km": 0,
    }
    base.update(overrides)
    return add_alert_priority(pd.DataFrame([base])).iloc[0]


class TestAlertPriority:
    def test_score_range_and_band(self):
        row = scored()
        assert 0 <= row["alert_priority"] <= 100
        assert row["priority_band"] == priority_band(row["alert_priority"])

    def test_persistent_industrial_source_is_routine(self):
        flare = scored(probability_industrial=0.99, active_days_30d=25, frp=30.0, storage_tank_count_2km=20)
        assert flare["priority_band"] == "Routine"

    def test_new_fire_near_tanks_is_critical(self):
        fire = scored(frp=20.0, nearest_storage_tank_km=0.2, storage_tank_count_2km=15)
        assert fire["priority_band"] == "Critical"

    def test_new_fire_at_industrial_site_still_escalates(self):
        # Looks industrial, but this spot has never burned before -> not routine.
        fire = scored(probability_industrial=0.95, active_days_30d=1, frp=20.0, nearest_storage_tank_km=0.3)
        assert fire["priority_band"] in {"Critical", "High"}

    @pytest.mark.parametrize(
        "field, low, high",
        [
            ("frp", 1.0, 30.0),
            ("nearest_storage_tank_km", 1.9, 0.1),
            ("active_days_30d", 20, 1),
        ],
    )
    def test_monotonic_factors(self, field, low, high):
        assert scored(**{field: high})["alert_priority"] > scored(**{field: low})["alert_priority"]

    def test_missing_osm_does_not_raise_priority(self):
        assert scored()["priority_hazard"] == 0

    def test_empty_frame(self):
        result = add_alert_priority(pd.DataFrame(columns=["frp"]))
        assert {"alert_priority", "priority_band"} <= set(result.columns)


class TestPredict:
    def test_reproduces_saved_predictions(self, saved_predictions):
        features = saved_predictions.drop(columns=PREDICTION_COLUMNS)
        result = predict(features, model=load_model(MODEL_FILE))
        np.testing.assert_allclose(result["probability_industrial"], saved_predictions["probability_industrial"])
        assert (result["risk_level"] == saved_predictions["risk_level"]).all()

    def test_empty_input(self):
        result = predict(pd.DataFrame(), model=load_model(MODEL_FILE))
        assert set(PREDICTION_COLUMNS) <= set(result.columns)

    def test_missing_features_raise(self):
        with pytest.raises(ValueError, match="missing"):
            predict(pd.DataFrame([detection()]), model=load_model(MODEL_FILE))

    @pytest.mark.parametrize("p, band", [(0.9, "High"), (0.7, "High"), (0.5, "Moderate"), (0.1, "Low")])
    def test_classify_risk(self, p, band):
        assert classify_risk(p) == band
