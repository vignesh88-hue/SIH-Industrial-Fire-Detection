# FireWatch Gujarat: industrial fire intelligence

**SIH 2026 · NTRO problem statement.** Satellites detect hundreds of thermal anomalies over Gujarat every month, and most come from the same places: refinery flares, steel plants and kilns that burn every day. Raw alerts drown real emergencies in routine industrial heat.

FireWatch takes NASA FIRMS VIIRS detections and **ranks each one by alert priority**. It learns which hotspots are routine persistent industrial sources and pushes them down. New, intense fires near storage tanks, power plants and chimneys rise to the top.

[**Live dashboard**](https://sih-industrial-fire-detection-frontend.onrender.com) · [**API docs**](https://sih-industrial-fire-detection.onrender.com/docs)

![Overview](docs/screenshots/overview.png)

## Results at a glance

On a 30-day window (390 detections):

| | |
| --- | --- |
| Detections needing attention (Critical + High) | **71** (18%) |
| Routine industrial detections filtered out | **195** (50%) |
| Persistent industrial sites found | **19** |
| Industrial-source ROC-AUC on *unseen areas*, from heat history only (no map data) | **0.87** |

The last number is the honest one. The full model scores 1.00, but only because the training labels come from a rule over the same features. See [Model and evaluation](#model-and-evaluation).

## How it works

```
NASA FIRMS VIIRS ──► 30-day persistence ──► OpenStreetMap context ──► Random Forest ──► Alert priority
 (375 m, daily)      (1 km BallTree)        (tanks, plants, chimneys)  (industrial?)     (0-100, 4 bands)
```

1. **Detect.** Download VIIRS NOAA-21 near-real-time fire detections for Gujarat, plus 29 extra days of history.
2. **Persistence.** For each detection, count how many days the same 1 km spot burned in the last 30 and 7 days, and how hot it was.
3. **Context.** Measure the distance to industrial land, power plants, storage tanks and chimneys from OpenStreetMap. A bundled extract for Gujarat and western India (7,520 sites, `Backend/data/osm_bundle.json.gz`, built from Geofabrik with `python -m pipeline.osm_bundle`) makes this work offline; the public Overpass API is only used for areas outside it.
4. **Classify.** A Random Forest estimates the probability that the source is routine industrial or persistent. Location is deliberately *not* a feature. Where OSM data is missing, a thermal-only model takes over.
5. **Prioritise.**

   ```
   priority = 100 × not_routine × (0.25 × novelty + 0.35 × intensity + 0.40 × hazard)
   ```

   Bands: **Critical** ≥ 65 · **High** ≥ 45 · **Watch** ≥ 25 · **Routine**.

   Every alert in the dashboard shows how each factor contributed.

| Alert detail | Live map |
| --- | --- |
| ![Alert detail](docs/screenshots/alert-detail.png) | ![Map](docs/screenshots/map.png) |
| **Industrial sites** | **Methodology** |
| ![Sites](docs/screenshots/sites.png) | ![Methodology](docs/screenshots/methodology.png) |

## Model and evaluation

There is no public ground truth of confirmed industrial fires, so labels come from **weak supervision**: a documented rule over persistence and OSM context (`Backend/pipeline/labels.py`). Detections the rule can't decide are left to the model.

All results use **spatial 5-fold cross-validation over 0.1° grid cells**, so the model is always tested on areas it never saw.

| Features | ROC-AUC | F1 |
| --- | --- | --- |
| Fire radiative power only (baseline) | 0.52 | – |
| Single satellite pass (FRP, brightness, day/night) | 0.50 | 0.71 |
| **+ 30-day FRP history (OSM-blind model)** | **0.87** | **0.83** |
| + persistence counts | 1.00 | 1.00 |
| + OpenStreetMap context (production) | 1.00 | 1.00 |

The 1.00 rows mean the model reproduces the labelling rule; they are not a claim of real-world accuracy. The meaningful result is the OSM-blind model: **it recognises industrial sources from their heat signature alone in regions it has never seen**, so it still works where OpenStreetMap coverage is poor. The full report is in `Backend/model/metrics.json` and on the dashboard's Methodology page.

## Quick start

### Docker (whole stack)

```bash
docker compose up --build
# Dashboard: http://localhost:5173    API docs: http://localhost:8000/docs
```

### Without Docker

```bash
# API
cd Backend
python -m venv .venv && .venv/Scripts/activate      # Windows (Linux/macOS: source .venv/bin/activate)
pip install -r requirements-dev.txt
uvicorn api.main:app --reload                       # http://localhost:8000/docs

# Dashboard (new terminal)
cd Frontend
npm ci
npm run dev                                         # http://localhost:5173
```

### Refresh the data

Get a free [NASA FIRMS map key](https://firms.modaps.eosdis.nasa.gov/api/map_key/), put `FIRMS_MAP_KEY=...` in `Backend/.env`, then:

```bash
cd Backend
python -m pipeline                  # last 30 days
python -m pipeline.train            # retrain both models and rewrite metrics.json
pytest                              # 50 tests
```

## Automatic data refresh

`.github/workflows/pipeline.yml` runs the pipeline on a 2-hour schedule; GitHub skips or delays many scheduled runs, so in practice it runs every few hours, which still picks up each twice-daily satellite pass. It commits the new predictions, and Render redeploys automatically. To turn it on, add your FIRMS key as a repository secret:

1. On GitHub, open the repo → **Settings** → **Secrets and variables** → **Actions** → **New repository secret**.
2. Name: `FIRMS_MAP_KEY`, value: your key → **Add secret**.
3. To run it immediately: **Actions** → **Refresh detections** → **Run workflow**.

Without the secret, the workflow skips itself with a warning.

## Project structure

```
Backend/
  pipeline/    FIRMS download, temporal + OSM features, models, alert priority, training
  api/         FastAPI service (typed schemas, /docs)
  model/       trained models + metrics.json
  data/        latest history, features, predictions
  tests/       pytest suite
Frontend/
  src/pages/   Overview, Live map, Alert queue, Industrial sites, Archive, Methodology
  src/components, src/lib, src/styles
  Backend_Integration/   deployment shim for the existing Render service
.github/workflows/       CI (lint, tests, build, Docker) and the daily refresh
```

More detail: [Backend/README.md](Backend/README.md) · [Frontend/README.md](Frontend/README.md)

## Limitations

- Labels come from a rule, not from confirmed incidents. Validating against field reports is the next step.
- VIIRS passes over India roughly twice a day, and cloud cover can hide short-lived fires.
- OpenStreetMap coverage of industrial infrastructure varies by district.

## Tech stack

Python · pandas · scikit-learn · FastAPI · React 19 · Vite · Leaflet · GitHub Actions · Docker · Render

Data: [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/) (VIIRS NOAA-21 NRT) · [OpenStreetMap](https://www.openstreetmap.org/) via Overpass
