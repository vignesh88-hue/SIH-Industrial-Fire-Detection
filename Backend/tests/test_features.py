import json

import numpy as np
import pandas as pd
import pytest

from pipeline.osm import OsmGridCache, extract_osm_features, grid_cell
from pipeline.temporal import TEMPORAL_COLUMNS, compute_temporal_features
from pipeline.utils import haversine_distance_km

from .conftest import detection


def test_haversine_known_distance():
    # One degree of latitude is ~111.2 km.
    assert haversine_distance_km(21.0, 72.0, 22.0, 72.0) == pytest.approx(111.19, abs=0.05)
    assert haversine_distance_km(21.0, 72.0, 21.0, 72.0) == 0


class TestTemporalFeatures:
    def test_matches_saved_features(self, saved_history, saved_predictions):
        features = compute_temporal_features(saved_history, saved_history)
        np.testing.assert_allclose(
            features[TEMPORAL_COLUMNS].to_numpy(float),
            saved_predictions[TEMPORAL_COLUMNS].to_numpy(float),
            atol=1e-9,
        )

    def test_window_and_radius(self):
        target = pd.DataFrame([detection(acq_date="2026-09-30")])
        history = pd.DataFrame(
            [
                detection(acq_date="2026-09-30", frp=10.0),  # same day (counted)
                detection(acq_date="2026-09-25", frp=4.0),  # within 7 days
                detection(acq_date="2026-09-01", frp=2.0),  # day 30 of window (counted)
                detection(acq_date="2026-08-31", frp=99.0),  # outside 30-day window
                detection(acq_date="2026-10-01", frp=99.0),  # future (excluded)
                detection(latitude=21.2, frp=99.0),  # ~11 km away (excluded)
            ]
        )
        row = compute_temporal_features(target, history).iloc[0]
        assert row["active_days_30d"] == 3
        assert row["total_detections_30d"] == 3
        assert row["max_frp_30d"] == 10.0
        assert row["recent_active_days_7d"] == 2
        assert row["recent_mean_frp_7d"] == pytest.approx(7.0)

    def test_empty_inputs(self):
        targets = pd.DataFrame([detection()])
        assert compute_temporal_features(targets, pd.DataFrame()).iloc[0]["active_days_30d"] == 0
        assert compute_temporal_features(pd.DataFrame(columns=targets.columns), targets).empty


class TestOsmFeatures:
    def test_unavailable_is_nan_not_zero(self):
        features = extract_osm_features(21.0, 72.0, None)
        assert all(np.isnan(v) for v in features.values())

    def test_distances_and_counts(self):
        elements = [
            {"type": "node", "id": 1, "lat": 21.001, "lon": 72.0, "tags": {"man_made": "storage_tank"}},
            {"type": "node", "id": 2, "lat": 21.05, "lon": 72.0, "tags": {"man_made": "storage_tank"}},  # 5.6 km
            {"type": "way", "id": 3, "center": {"lat": 21.0, "lon": 72.01}, "tags": {"landuse": "industrial"}},
            {"type": "node", "id": 4, "lat": 21.0, "lon": 72.0, "tags": {"power": "substation"}},
        ]
        features = extract_osm_features(21.0, 72.0, elements)
        assert features["nearest_storage_tank_km"] == pytest.approx(0.111, abs=0.001)
        assert features["storage_tank_count_2km"] == 1
        assert features["substation_count_2km"] == 1
        assert features["nearest_industrial_km"] == pytest.approx(1.04, abs=0.01)
        assert np.isnan(features["nearest_power_plant_km"])

    def test_cache_merges_neighbours_and_deduplicates(self, tmp_path):
        tank = {"type": "node", "id": 7, "lat": 21.0, "lon": 72.0, "tags": {"man_made": "storage_tank"}}
        calls = []

        def fake_fetch(south, west, north, east):
            calls.append((south, west))
            return [tank]  # every cell returns the same element

        cache = OsmGridCache(cache_dir=tmp_path, fetch=fake_fetch, polite_delay=0)
        elements = cache.around(21.05, 72.05)
        assert len(calls) == 9
        assert elements == [tank]

        ci, cj = grid_cell(21.05, 72.05)
        assert json.loads((tmp_path / f"cell_{ci}_{cj}.json").read_text()) == [tank]

        # Second lookup is served from memory.
        cache.around(21.05, 72.05)
        assert len(calls) == 9

    def test_failed_cell_is_reported_and_not_cached(self, tmp_path):
        cache = OsmGridCache(cache_dir=tmp_path, fetch=lambda *a: None, polite_delay=0)
        assert cache.around(21.05, 72.05) is None
        assert cache.failed
        assert not list(tmp_path.glob("*.json"))

    def test_stops_fetching_after_repeated_failures(self, tmp_path):
        calls = []

        def failing_fetch(*args):
            calls.append(args)
            return None

        cache = OsmGridCache(cache_dir=tmp_path, fetch=failing_fetch, polite_delay=0, max_consecutive_failures=2)
        for lat in (21.05, 22.05, 23.05):
            assert cache.around(lat, 72.05) is None
        assert len(calls) == 2
        assert cache.stopped_reason

    def test_time_budget_stops_new_fetches_but_cache_still_used(self, tmp_path):
        tank = {"type": "node", "id": 7, "lat": 21.0, "lon": 72.0, "tags": {}}
        now = [0.0]
        calls = []

        def fetch(*args):
            calls.append(args)
            now[0] += 10  # each query takes 10 "seconds"
            return [tank]

        cache = OsmGridCache(cache_dir=tmp_path, fetch=fetch, polite_delay=0, time_budget_s=95, clock=lambda: now[0])
        assert cache.around(21.05, 72.05) == [tank]  # 9 cells, 90 s
        assert cache.around(25.05, 72.05) is None  # budget exhausted part-way
        assert len(calls) == 10
        # Cells already downloaded keep working after the budget is spent.
        assert cache.around(21.05, 72.05) == [tank]
