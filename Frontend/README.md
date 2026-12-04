# SIH Industrial Fire Detection — Frontend & API

React + Vite dashboard and the FastAPI service that serves the predictions
produced by `Backend/pipeline.py`.

## API (`Backend_Integration/`)

```bash
cd Frontend/Backend_Integration
pip install -r requirements.txt
uvicorn app:app --reload --port 8000
```

The API reads `Backend/data/predictions_final.csv` and picks up new versions
automatically when the pipeline rewrites the file.

| Endpoint | Description |
| --- | --- |
| `GET /health` | Status, row count, data date range and data age |
| `GET /api/detections` | Detections, newest first. Query: `risk` (repeatable: High/Moderate/Low), `industrial` (true/false), `start`, `end` (YYYY-MM-DD), `limit`, `offset`. Total in `X-Total-Count` header |
| `GET /api/detections/{id}` | One detection by its stable ID |
| `GET /api/summary` | Counts per risk level and FRP statistics |

Environment variables:

- `PREDICTIONS_FILE` — override the predictions CSV path
- `CORS_ORIGINS` — extra allowed origins, comma separated

## Dashboard

```bash
cd Frontend
npm install
npm run dev        # http://localhost:5173
npm run lint
npm run build
```

Set `VITE_API_URL` to point at the API (default `http://127.0.0.1:8000`).
The dashboard refreshes data every 5 minutes.

Views:

- **Live Operational Map** — detections coloured by risk, filterable, with a detail inspector
- **Detection Archive** — searchable, filterable table of all detections with full feature details
- **Industrial Sources** — detections classified as industrial, grouped into ~2 km sites

### Code layout

```
src/
  App.jsx                 view switching + loading / error / empty states
  hooks/useDetections.js  fetches /api/detections and /health, auto-refresh
  lib/api.js              API client
  lib/detections.js       API record -> UI model, formatting, site grouping
  components/             Header, LiveView, ArchiveView, RoutineView, StateMessage
```
