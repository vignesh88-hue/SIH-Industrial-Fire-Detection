# SIH Industrial Fire Detection — Dashboard

React + Vite dashboard for the API in [`../Backend`](../Backend/README.md)
(start it with `uvicorn api.main:app --port 8000` from `Backend/`).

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
