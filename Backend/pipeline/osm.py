"""Stage 3: OpenStreetMap infrastructure features, cached per grid cell."""

import json
import logging
import time

import numpy as np
import pandas as pd
import requests

from .config import (
    OSM_CACHE_DIR,
    OSM_COLUMNS,
    OSM_COUNT_RADIUS_KM,
    OSM_GRID_SIZE,
    OSM_MAX_FAILURES,
    OSM_TIME_BUDGET_MINUTES,
    OVERPASS_URLS,
)
from .utils import haversine_distance_km, http_request

log = logging.getLogger(__name__)


def grid_cell(lat, lon):
    """Integer index of the grid cell containing a point."""
    return int(np.floor(lat / OSM_GRID_SIZE)), int(np.floor(lon / OSM_GRID_SIZE))


def query_overpass(south, west, north, east):
    """Query Overpass for infrastructure in a bounding box. Returns None if all servers fail."""
    bbox = f"{south:.4f},{west:.4f},{north:.4f},{east:.4f}"
    query = f"""
    [out:json][timeout:90];
    (
      nwr["landuse"="industrial"]({bbox});
      nwr["industrial"]({bbox});
      nwr["power"="plant"]({bbox});
      nwr["man_made"="storage_tank"]({bbox});
      nwr["man_made"="chimney"]({bbox});
      nwr["power"="substation"]({bbox});
    );
    out center;
    """
    for url in OVERPASS_URLS:
        try:
            response = http_request("POST", url, retries=1, data={"data": query}, timeout=120)
            return response.json().get("elements", [])
        except (requests.exceptions.RequestException, ValueError) as error:
            log.warning("    Overpass %s failed: %s", url, type(error).__name__)
    return None


class OsmGridCache:
    """
    Per-cell disk cache of Overpass results. Failed cells are not cached, so they retry next run.

    Network fetching stops once `time_budget_s` is spent or after `max_failures`
    failed cells (Overpass down or rate-limiting). Remaining uncached cells are
    treated as unavailable, so those detections fall back to the OSM-blind model instead
    of the whole run stalling. The cache fills up over successive runs.
    """

    def __init__(
        self,
        cache_dir=OSM_CACHE_DIR,
        fetch=query_overpass,
        polite_delay=1.0,
        time_budget_s=OSM_TIME_BUDGET_MINUTES * 60,
        max_failures=OSM_MAX_FAILURES,
        clock=time.monotonic,
        bundle=None,
    ):
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.fetch = fetch
        self.polite_delay = polite_delay
        self.clock = clock
        self.deadline = None if time_budget_s is None else clock() + time_budget_s
        self.max_failures = max_failures
        self.failures = 0
        self.stopped_reason = None
        self.memory = {}
        self.failed = set()
        # Committed regional bundle (see osm_bundle.py): offline lookups, no Overpass needed.
        if bundle is None:
            from .osm_bundle import OsmBundle

            bundle = OsmBundle()
        self.bundle = bundle

    def _can_fetch(self):
        if self.stopped_reason:
            return False
        if self.deadline is not None and self.clock() > self.deadline:
            self.stopped_reason = "time budget used up"
        elif self.max_failures and self.failures >= self.max_failures:
            self.stopped_reason = f"{self.failures} cells failed"
        if self.stopped_reason:
            log.warning("Stopping OSM downloads (%s); remaining cells use the OSM-blind model.", self.stopped_reason)
            return False
        return True

    def get(self, cell):
        if cell in self.memory:
            return self.memory[cell]

        cache_file = self.cache_dir / f"cell_{cell[0]}_{cell[1]}.json"
        bundled = self.bundle.get(cell) if self.bundle else None
        if bundled is not None:
            elements = bundled
        elif cache_file.exists():
            elements = json.loads(cache_file.read_text(encoding="utf-8"))
        elif not self._can_fetch():
            elements = None
            self.failed.add(cell)
        else:
            south, west = cell[0] * OSM_GRID_SIZE, cell[1] * OSM_GRID_SIZE
            log.info("  Querying OSM cell %s", cell)
            elements = self.fetch(south, west, south + OSM_GRID_SIZE, west + OSM_GRID_SIZE)
            if elements is None:
                self.failed.add(cell)
                self.failures += 1
            else:
                cache_file.write_text(json.dumps(elements), encoding="utf-8")
                time.sleep(self.polite_delay)  # be polite to public Overpass servers

        self.memory[cell] = elements
        return elements

    def around(self, lat, lon):
        """
        Elements from the point's cell and its 8 neighbours (so features near
        cell edges are correct), de-duplicated. Returns None if any cell failed.
        """
        ci, cj = grid_cell(lat, lon)
        merged = {}
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                elements = self.get((ci + di, cj + dj))
                if elements is None:
                    return None
                for element in elements:
                    merged[(element.get("type"), element.get("id"))] = element
        return list(merged.values())


def extract_osm_features(latitude, longitude, osm_elements, radius_km=OSM_COUNT_RADIUS_KM):
    """Convert OSM elements into numerical infrastructure features for one detection."""
    if osm_elements is None:
        # OSM unavailable: unknown, not "no infrastructure". The model handles NaN.
        return {column: np.nan for column in OSM_COLUMNS}

    distances = {"industrial": [], "power_plant": [], "storage_tank": [], "chimney": []}
    counts = {"storage_tank": 0, "chimney": 0, "substation": 0}

    for element in osm_elements:
        tags = element.get("tags", {})
        point = element if "lat" in element else element.get("center", {})
        element_lat, element_lon = point.get("lat"), point.get("lon")
        if element_lat is None or element_lon is None:
            continue

        distance = float(haversine_distance_km(latitude, longitude, element_lat, element_lon))
        near = distance <= radius_km

        if tags.get("landuse") == "industrial" or "industrial" in tags:
            distances["industrial"].append(distance)
        if tags.get("power") == "plant":
            distances["power_plant"].append(distance)
        if tags.get("man_made") == "storage_tank":
            distances["storage_tank"].append(distance)
            counts["storage_tank"] += near
        if tags.get("man_made") == "chimney":
            distances["chimney"].append(distance)
            counts["chimney"] += near
        if tags.get("power") == "substation":
            counts["substation"] += near

    def nearest(values):
        return min(values) if values else np.nan

    return {
        "nearest_industrial_km": nearest(distances["industrial"]),
        "nearest_power_plant_km": nearest(distances["power_plant"]),
        "nearest_storage_tank_km": nearest(distances["storage_tank"]),
        "nearest_chimney_km": nearest(distances["chimney"]),
        "storage_tank_count_2km": counts["storage_tank"],
        "chimney_count_2km": counts["chimney"],
        "substation_count_2km": counts["substation"],
    }


def compute_osm_features(targets, cache=None):
    cache = cache or OsmGridCache()
    rows = []
    for i, (lat, lon) in enumerate(zip(targets["latitude"], targets["longitude"], strict=True)):
        if i % 50 == 0:
            log.info("  OSM features %d/%d", i + 1, len(targets))
        rows.append(extract_osm_features(lat, lon, cache.around(lat, lon)))

    osm_df = pd.DataFrame(rows, columns=OSM_COLUMNS)
    osm_df["osm_data_available"] = osm_df[OSM_COLUMNS].notna().any(axis=1).astype(int)

    if cache.failed:
        log.warning(
            "OSM unavailable for %d cell(s); %d detections have missing OSM features "
            "(will be retried on the next run).",
            len(cache.failed),
            int((osm_df["osm_data_available"] == 0).sum()),
        )
    return osm_df
