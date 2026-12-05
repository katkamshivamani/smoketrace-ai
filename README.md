# SmokeTrace AI — Synthetic Environmental Hazard Intelligence Platform

> **SYNTHETIC DEMO ENVIRONMENT — ALL DATA IS SIMULATED**  
> SmokeTrace AI runs 100% locally on generated synthetic data in the fictional **Nova City** coordinate space. No external environmental APIs, real sensors, real locations, or API keys are used.

## Quick Start (One Command, Single Port `8000`)

**Windows:**
```bat
scripts\run.bat
```

**macOS / Linux:**
```bash
bash scripts/run.sh
```

Once running, open:
- **Dashboard:** `http://localhost:8000`
- **API Docs (Swagger):** `http://localhost:8000/docs`

## Architecture Overview

- **Backend (`backend/app/`):** FastAPI + SQLite + SQLAlchemy + WebSockets/SSE + Scikit-Learn (`DBSCAN` + `IsolationForest`) + Haversine geospatial & proximity notification engine + Sentinel-inspired immutable Historical Editions.
- **Frontend (`frontend/src/`):** React + TypeScript + Tailwind CSS + Offline Leaflet Map + Recharts, built to `frontend/dist` and served directly by FastAPI on port `8000`.
- **Routes:** `/`, `/map`, `/incidents`, `/incidents/:id`, `/analytics`, `/notifications`, `/sensors`, `/archive`, `/editions/:id`, `/settings`, `/about`, `/docs`.
