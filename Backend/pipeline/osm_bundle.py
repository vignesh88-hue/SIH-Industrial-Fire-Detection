"""
Regional OpenStreetMap bundle: every infrastructure feature the model uses, for the
monitored area, extracted once from a Geofabrik OSM extract and committed to the repo.

Public Overpass servers are often at capacity, so scheduled pipeline runs must not
depend on them. With the bundle, OSM features are computed offline; Overpass is only
queried for grid cells the bundle does not cover (outside the extract's boundary).

Rebuild (needs `pip install osmium`, ~250 MB download):

    curl -LO https://download.geofabrik.de/asia/india/western-zone-latest.osm.pbf
    curl -LO https://download.geofabrik.de/asia/india/western-zone.poly
    python -m pipeline.osm_bundle western-zone-latest.osm.pbf western-zone.poly
"""

import argparse
import gzip
import json
import logging
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from .config import FIRMS_AREA, OSM_BUNDLE_FILE, OSM_GRID_SIZE

log = logging.getLogger(__name__)

KEEP_TAGS = ("landuse", "industrial", "power", "man_made")
MARGIN_DEG = 0.2  # also covers the neighbour cells of detections at the area's edge


def _cell(lat, lon):
    return int(np.floor(lat / OSM_GRID_SIZE)), int(np.floor(lon / OSM_GRID_SIZE))


def _key(cell):
    return f"{cell[0]}_{cell[1]}"


def bundle_area():
    west, south, east, north = (float(v) for v in FIRMS_AREA.split(","))
    return south - MARGIN_DEG, west - MARGIN_DEG, north + MARGIN_DEG, east + MARGIN_DEG


def is_relevant(tags):
    """Same selection as the Overpass query in osm.py."""
    return (
        tags.get("landuse") == "industrial"
        or "industrial" in tags
        or tags.get("power") in ("plant", "substation")
        or tags.get("man_made") in ("storage_tank", "chimney")
    )


def compact(element):
    """Reduce an Overpass-style element to its point and the tags the features read."""
    point = element if "lat" in element else element.get("center", {})
    if point.get("lat") is None:
        return None
    tags = {k: v for k, v in element.get("tags", {}).items() if k in KEEP_TAGS}
    return {
        "type": element["type"],
        "id": element["id"],
        "lat": round(point["lat"], 6),
        "lon": round(point["lon"], 6),
        "tags": tags,
    }


def read_poly(path):
    """Outer rings of an Osmosis .poly file as lists of (lon, lat); holes are skipped."""
    rings, section = [], None
    for line in (raw.strip() for raw in Path(path).read_text().splitlines()[1:]):
        if not line:
            continue
        if section is None:
            if line == "END":
                break  # end of file
            section = {"hole": line.startswith("!"), "points": []}
        elif line == "END":
            if not section["hole"]:
                rings.append(section["points"])
            section = None
        else:
            lon, lat = (float(v) for v in line.split()[:2])
            section["points"].append((lon, lat))
    return rings


def _inside(lon, lat, ring):
    inside, j = False, len(ring) - 1
    for i, (xi, yi) in enumerate(ring):
        xj, yj = ring[j]
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def covered_cells(rings):
    """Grid cells in the monitored area whose four corners all lie inside the extract."""
    south, west, north, east = bundle_area()
    (i0, j0), (i1, j1) = _cell(south, west), _cell(north, east)
    covered = []
    for i in range(i0, i1 + 1):
        for j in range(j0, j1 + 1):
            lat, lon = i * OSM_GRID_SIZE, j * OSM_GRID_SIZE
            corners = [(lon, lat), (lon + OSM_GRID_SIZE, lat), (lon, lat + OSM_GRID_SIZE)]
            corners.append((lon + OSM_GRID_SIZE, lat + OSM_GRID_SIZE))
            if all(any(_inside(x, y, ring) for ring in rings) for x, y in corners):
                covered.append(_key((i, j)))
    return covered


def extract_elements(pbf_path):
    """Relevant nodes, ways and multipolygon relations, each reduced to its bbox centre (like Overpass `out center`)."""
    import osmium  # build-time dependency only

    south, west, north, east = bundle_area()
    elements = []

    def add(kind, osm_id, lat, lon, tags):
        if south <= lat <= north and west <= lon <= east:
            elements.append(compact({"type": kind, "id": osm_id, "lat": lat, "lon": lon, "tags": tags}))

    def centre(points):
        lats, lons = [p.lat for p in points], [p.lon for p in points]
        return (min(lats) + max(lats)) / 2, (min(lons) + max(lons)) / 2

    # Only assemble multipolygons that can matter (assembling every relation in the
    # region exhausts memory); node locations go to a disk-backed index.
    class OnlyRelevantRelations:
        # pyosmium filter protocol: returning True drops the object.
        def relation(self, relation):
            return not is_relevant(dict(relation.tags))

    # ignore_cleanup_errors: on Windows osmium may still hold the index file open.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        index = f"sparse_file_array,{Path(tmp) / 'nodes.idx'}"
        processor = osmium.FileProcessor(str(pbf_path)).with_locations(index)
        processor = processor.with_areas(OnlyRelevantRelations())
        _collect(processor, add, centre, osmium)
        del processor
    return [e for e in elements if e is not None]


def _collect(processor, add, centre, osmium):
    for obj in processor:
        tags = dict(obj.tags)
        if not tags or not is_relevant(tags):
            continue
        try:
            if obj.is_node():
                add("node", obj.id, obj.location.lat, obj.location.lon, tags)
            elif obj.is_way():
                points = [n.location for n in obj.nodes if n.location.valid()]
                if points:
                    add("way", obj.id, *centre(points), tags)
            elif obj.is_area() and not obj.from_way():
                points = [n for ring in obj.outer_rings() for n in ring]
                if points:
                    add("relation", obj.orig_id(), *centre(points), tags)
        except osmium.InvalidLocationError:
            continue


def build(pbf_path, poly_path, out_path=OSM_BUNDLE_FILE):
    covered = covered_cells(read_poly(poly_path))
    log.info("%d grid cells covered by the extract boundary", len(covered))
    elements = extract_elements(pbf_path)

    cells = {}
    for element in elements:
        cells.setdefault(_key(_cell(element["lat"], element["lon"])), []).append(element)

    bundle = {
        "source": Path(pbf_path).name,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "grid_size": OSM_GRID_SIZE,
        "elements": len(elements),
        "covered": covered,
        "cells": cells,
    }
    with gzip.open(out_path, "wt", encoding="utf-8") as fh:
        json.dump(bundle, fh, separators=(",", ":"))
    log.info("Wrote %d elements (%d cells with data) to %s", len(elements), len(cells), out_path)


class OsmBundle:
    """Read-only lookup of bundled elements by grid cell."""

    def __init__(self, path=OSM_BUNDLE_FILE):
        self.available = Path(path).exists()
        self.cells, self.covered = {}, set()
        if self.available:
            with gzip.open(path, "rt", encoding="utf-8") as fh:
                data = json.load(fh)
            self.cells, self.covered = data["cells"], set(data["covered"])
            log.info("Loaded OSM bundle: %s elements from %s", data["elements"], data.get("source"))

    def get(self, cell):
        """Elements for the cell ([] if none mapped), or None if the bundle does not cover it."""
        key = _key(cell)
        if key not in self.covered:
            return None
        return self.cells.get(key, [])


def main(argv=None):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(prog="python -m pipeline.osm_bundle", description="Build the OSM bundle")
    parser.add_argument("pbf", help="Geofabrik .osm.pbf extract")
    parser.add_argument("poly", help="Matching Geofabrik .poly boundary")
    args = parser.parse_args(argv)
    build(args.pbf, args.poly)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
