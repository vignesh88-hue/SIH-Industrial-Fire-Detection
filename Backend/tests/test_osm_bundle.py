import gzip
import json

from pipeline.osm import OsmGridCache, grid_cell
from pipeline.osm_bundle import OsmBundle, compact, covered_cells, is_relevant, read_poly


def write_bundle(path, cells, covered):
    with gzip.open(path, "wt", encoding="utf-8") as fh:
        json.dump({"generated_at": "x", "grid_size": 0.1, "elements": 1, "covered": covered, "cells": cells}, fh)
    return OsmBundle(path=path)


def test_compact_keeps_point_and_relevant_tags():
    tags = {"man_made": "storage_tank", "name": "T"}
    way = {"type": "way", "id": 5, "center": {"lat": 21.1, "lon": 72.6}, "tags": tags}
    assert compact(way) == {"type": "way", "id": 5, "lat": 21.1, "lon": 72.6, "tags": {"man_made": "storage_tank"}}
    assert compact({"type": "way", "id": 6, "tags": {}}) is None


def test_bundle_covers_area_and_returns_empty_for_empty_cells(tmp_path):
    tank = {"type": "node", "id": 1, "lat": 21.05, "lon": 72.05, "tags": {"man_made": "storage_tank"}}
    ci, cj = grid_cell(21.05, 72.05)
    covered = [f"{ci + di}_{cj + dj}" for di in (-1, 0, 1) for dj in (-1, 0, 1)]
    bundle = write_bundle(tmp_path / "b.json.gz", {f"{ci}_{cj}": [tank]}, covered)
    assert bundle.get((ci, cj)) == [tank]
    assert bundle.get((ci + 1, cj)) == []  # inside the area, nothing mapped
    assert bundle.get(grid_cell(25.5, 72.0)) is None  # outside the area


def test_cache_uses_bundle_without_network(tmp_path):
    tank = {"type": "node", "id": 1, "lat": 21.05, "lon": 72.05, "tags": {"man_made": "storage_tank"}}
    ci, cj = grid_cell(21.05, 72.05)
    covered = [f"{ci + di}_{cj + dj}" for di in (-1, 0, 1) for dj in (-1, 0, 1)]
    bundle = write_bundle(tmp_path / "b.json.gz", {f"{ci}_{cj}": [tank]}, covered)
    calls = []
    cache = OsmGridCache(cache_dir=tmp_path / "c", fetch=lambda *a: calls.append(a), polite_delay=0, bundle=bundle)
    assert cache.around(21.05, 72.05) == [tank]
    assert calls == []


def test_poly_coverage(tmp_path):
    poly = tmp_path / "area.poly"
    poly.write_text("area\n1\n  72.0 21.0\n  72.5 21.0\n  72.5 21.5\n  72.0 21.5\nEND\nEND\n")
    rings = read_poly(poly)
    assert rings == [[(72.0, 21.0), (72.5, 21.0), (72.5, 21.5), (72.0, 21.5)]]
    covered = set(covered_cells(rings))
    assert f"{grid_cell(21.25, 72.25)[0]}_{grid_cell(21.25, 72.25)[1]}" in covered
    assert f"{grid_cell(22.25, 72.25)[0]}_{grid_cell(22.25, 72.25)[1]}" not in covered


def test_relevance_matches_overpass_query():
    assert is_relevant({"man_made": "storage_tank"})
    assert is_relevant({"industrial": "oil"})
    assert is_relevant({"power": "substation"})
    assert not is_relevant({"power": "line"})
