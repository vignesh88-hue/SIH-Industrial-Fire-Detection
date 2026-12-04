import pandas as pd
import pytest

from pipeline import cli, config
from pipeline.osm import OsmGridCache


@pytest.fixture
def isolated_paths(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "FIRMS_HISTORY_FILE", tmp_path / "history.csv")
    monkeypatch.setattr(config, "FINAL_FEATURES_FILE", tmp_path / "features.csv")
    monkeypatch.setattr(config, "PREDICTIONS_FILE", tmp_path / "predictions.csv")
    return tmp_path


def fake_cache(tmp_path):
    tank = {"type": "node", "id": 1, "lat": 21.1, "lon": 72.63, "tags": {"man_made": "storage_tank"}}
    return OsmGridCache(cache_dir=tmp_path / "osm", fetch=lambda *a: [tank], polite_delay=0)


def test_end_to_end_with_stubbed_sources(isolated_paths, saved_history):
    requested = {}

    def download(start, end):
        requested.update(start=start, end=end)
        dates = pd.to_datetime(saved_history["acq_date"])
        return saved_history[dates.between(start, end)].reset_index(drop=True)

    result = cli.run_pipeline("2026-09-20", "2026-09-25", download=download, osm_cache=fake_cache(isolated_paths))

    # 29-day look-back is requested so early detections have full history.
    assert requested["start"] == pd.Timestamp("2026-08-22")
    assert not result.empty
    assert pd.to_datetime(result["acq_date"]).between("2026-09-20", "2026-09-25").all()
    assert {"probability_industrial", "alert_priority", "priority_band", "osm_data_available"} <= set(result.columns)

    written = pd.read_csv(isolated_paths / "predictions.csv")
    assert len(written) == len(result)


def test_no_detections_writes_empty_file(isolated_paths):
    result = cli.run_pipeline(
        "2026-09-20", "2026-09-25", download=lambda s, e: pd.DataFrame(), osm_cache=fake_cache(isolated_paths)
    )
    assert result.empty
    assert (isolated_paths / "predictions.csv").exists()


def test_rejects_reversed_dates(isolated_paths):
    with pytest.raises(ValueError):
        cli.run_pipeline("2026-09-25", "2026-09-20", download=lambda s, e: pd.DataFrame())


def test_resolve_dates_rolling_window():
    args = cli.parse_args(["--end", "2026-09-30", "--days", "10"])
    assert cli.resolve_dates(args) == (pd.Timestamp("2026-09-21"), pd.Timestamp("2026-09-30"))


def test_missing_key_fails_clearly(monkeypatch, tmp_path):
    from pipeline import firms

    monkeypatch.delenv("FIRMS_MAP_KEY", raising=False)
    monkeypatch.setattr(firms, "load_env_file", lambda: None)
    with pytest.raises(RuntimeError, match="FIRMS_MAP_KEY"):
        firms.get_firms_map_key()
