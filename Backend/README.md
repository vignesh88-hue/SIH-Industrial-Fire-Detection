# Backend — pipeline and API

```
Backend/
├── pipeline/            data pipeline (python -m pipeline)
│   ├── firms.py         1. download NASA FIRMS VIIRS detections (+29-day look-back)
│   ├── temporal.py      2. persistence features (BallTree, 1 km / 30 days)
│   ├── osm.py           3. OpenStreetMap infrastructure features (cached grid cells)
│   ├── predict.py       4. industrial-source classifiers (context + OSM-blind Random Forests)
│   ├── scoring.py       5. alert priority (0-100) and priority bands
│   ├── labels.py        weak-labelling rule used for training
│   ├── train.py         training + spatial cross-validation report (python -m pipeline.train)
│   ├── cli.py           orchestration + CLI
│   └── config.py        constants and paths
├── api/                 FastAPI service (uvicorn api.main:app)
│   ├── main.py          app factory, CORS
│   ├── routers.py       endpoints
│   ├── schemas.py       typed response models (OpenAPI at /docs)
│   ├── repository.py    cached access to predictions_final.csv
│   ├── analytics.py     summary, sites, daily stats
│   └── model_info.py    model card
├── tests/               pytest suite
├── model/               trained classifiers + metrics.json
└── data/                pipeline outputs (predictions_final.csv is served by the API)
```

## Setup

```bash
cd Backend
python -m venv .venv
.venv/Scripts/activate        # Windows  (Linux/macOS: source .venv/bin/activate)
pip install -r requirements-dev.txt
```

## Run the pipeline

Put your NASA FIRMS key in `Backend/.env` (see `.env.example`), then:

```bash
python -m pipeline                          # last 30 days ending today (UTC)
python -m pipeline --start 2026-08-27 --end 2026-09-25
python -m pipeline --interval-hours 6       # refresh every 6 hours
```

## Run the API

```bash
uvicorn api.main:app --reload --port 8000   # docs at http://127.0.0.1:8000/docs
```

| Endpoint | Description |
| --- | --- |
| `GET /health` | Status, row count, date range and data age |
| `GET /api/detections` | Filters: `band` (Critical/High/Watch/Routine, repeatable), `risk`, `industrial`, `min_priority`, `start`, `end`; `sort=time\|priority`; `limit`, `offset`. Total in `X-Total-Count` |
| `GET /api/detections/{id}` | One detection by stable ID |
| `GET /api/summary` | Totals per class and priority band, FRP statistics |
| `GET /api/sites` | Industrial detections grouped into ~2 km sites |
| `GET /api/stats/daily` | Per-day counts by class and priority band |
| `GET /api/model` | Model card: features, importances, metrics, priority formula |

Environment variables: `PREDICTIONS_FILE`, `MODEL_FILE`, `METRICS_FILE`, `CORS_ORIGINS` (comma separated).

## Alert priority

The classifier answers *"is this a routine industrial source?"*. Operators need *"what should we look at first?"*:

```
alert_priority = 100 x non_routine x (0.25 novelty + 0.35 intensity + 0.40 hazard)
```

| Factor | Meaning |
| --- | --- |
| `non_routine` | 1 − P(industrial) × persistence. Only an industrial-looking source that burns on many days is routine (e.g. a gas flare) |
| `novelty` | Few active days at this location in the last 30 |
| `intensity` | Fire radiative power, log scale (≥ 50 MW → 1) |
| `hazard` | Proximity to storage tanks, power plants and chimneys within 2 km |

Bands: **Critical** ≥ 65, **High** ≥ 45, **Watch** ≥ 25, **Routine** < 25.

## Model training and evaluation

```bash
python -m pipeline.train      # trains both models, writes model/metrics.json
python -m pipeline --rescore  # re-scores data/final_features.csv with the new models
```

**Labels.** There is no ground-truth list of industrial fires, so labels come from a
transparent rule ([`pipeline/labels.py`](pipeline/labels.py)): persistent detections near
industrial land use are industrial; one-off detections far from any infrastructure are not;
everything else is left unlabelled. The rule reproduces the original training labels exactly.
Current data: 216 labelled (164 industrial, 52 not), 174 unlabelled.

**Models.** Neither model sees latitude/longitude, so they cannot memorise locations.

- **Context model** (production): satellite, persistence and OpenStreetMap features.
- **OSM-blind model**: satellite intensity only. Used automatically for detections whose
  OpenStreetMap data could not be fetched.

**Evaluation**: Spatial 5-fold GroupKFold over 0.1 degree grid cells (every fold is tested on areas the model never saw).

| Features | ROC-AUC | F1 | Precision | Recall |
| --- | --- | --- | --- | --- |
| Single satellite pass (FRP, brightness, day/night) | 0.503 | 0.707 | 0.779 | 0.646 |
| + 30-day FRP history (OSM-blind model) | 0.870 | 0.833 | 0.919 | 0.762 |
| + persistence counts | 1.000 | 1.000 | 1.000 | 1.000 |
| + OpenStreetMap context (production model) | 1.000 | 1.000 | 1.000 | 1.000 |

FRP-only baseline ROC-AUC: 0.515.

**Reading these numbers honestly**

- One satellite pass cannot tell an industrial flare from another fire (≈ chance).
- The 30-day intensity history alone, with no map data, reaches ROC-AUC 0.87 on unseen areas.
  This is what lets the system flag likely industrial sources where OpenStreetMap has no coverage.
- Models that also see persistence counts score 1.0 because the labelling rule is defined on them.
  That measures agreement with the rule, not real-world accuracy. Their value is calibrated
  probabilities for the 174 detections the rule cannot decide.
- Validating against confirmed incidents (e.g. a manually checked sample) is the next step.

## Quality

```bash
pytest -q
ruff check . && ruff format --check .
```

## Deploying on Render

The existing Render service runs from `Frontend/Backend_Integration/`. That folder
contains only a small entry point (`app.py` loads `Backend/api`) and a
`requirements.txt` that includes `Backend/requirements.txt`, so the current
Render settings keep working with no changes.

For a new service you can point Render at this folder directly:

- Root directory: `Backend`
- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn api.main:app --host 0.0.0.0 --port $PORT`
- Python 3.10–3.13
