# SmokeTrace AI — Integration & Audit Report

**Status:** Integration & Synthetic Environment Complete and Verified  
**Target:** 100% Synthetic Environmental Hazard Intelligence Platform (Single-Port `http://localhost:8000`)  

---

## 1. Repository Audit & Original Branch Inventory

| Branch | Contributor | Primary Scope | Key Original Files |
|---|---|---|---|
| `origin/person1-data-integration` | Person 1 | Data ingestion, schemas, normalization, mock data | `backend/app/schemas/observations.py`, `backend/app/services/common.py`, `firms.py`, `openaq.py`, `weather.py`, `mock_data.py`, `ingestion.py`, `cache.py`, `backend/app/routes/data.py`, `docs/DATA_CONTRACTS.md` |
| `origin/ml-engine` | Person 2 | DBSCAN fire clustering, Isolation Forest AQ anomaly detection | `backend/app/ml/fire_clustering.py`, `aq_anomaly_detection.py`, `feature_engineering.py`, `ml_pipeline.py`, `model_loader.py`, `model_training.py`, `audit_ml_engine.py`, `tests/test_*.py` |
| `origin/person3-backend` | Person 3 | FastAPI backend, geospatial pairing, wind alignment, priority scoring | `backend/app/core/geo.py`, `freshness.py`, `pipeline.py`, `cache.py`, `backend/app/ml/risk_engine.py`, `backend/app/routes/{data,incidents,system}.py`, `backend/app/schemas.py`, `backend/app/main.py` |
| `origin/frontend` | Person 4 | React + TypeScript + Vite + Tailwind + Leaflet + Recharts dashboard | `src/pages/{Dashboard,FireMonitoring,AirQuality,IncidentAnalysis,About}.tsx`, `src/components/**`, `src/api/**`, `package.json`, `vite.config.ts` |

---

## 2. File-Level Integration Manifest

| Existing Feature | Original File | Contributor / Branch | Integration Destination | Final Status | Consolidation Notes |
|---|---|---|---|---|---|
| Observation Schemas | `backend/app/schemas/observations.py` | Person 1 (`person1-data-integration`) | `backend/app/schemas/observations.py` | Preserved & Adapted | Extended with synthetic district IDs and simulated status flags |
| UTC & Validation Helpers | `backend/app/services/common.py` | Person 1 (`person1-data-integration`) | `backend/app/services/common.py` | Preserved | Removed external HTTP fetchers; retained UTC parsing & no-fake-zeroes validation |
| NASA FIRMS / OpenAQ / Open-Meteo | `firms.py`, `openaq.py`, `weather.py` | Person 1 (`person1-data-integration`) | **Removed from execution path** | Decommissioned | Replaced by `synthetic_data.py`, `simulation_engine.py`, `mock_environment.py` |
| DBSCAN Fire Clustering | `backend/app/ml/fire_clustering.py` | Person 2 (`ml-engine`) | `backend/app/ml/fire_clustering.py` + `hotspot_clustering.py` | Preserved & Wrapped | Operates on synthetic fire observations; exposed via `/api/ml/hotspots` |
| Isolation Forest AQ Anomaly | `backend/app/ml/aq_anomaly_detection.py` | Person 2 (`ml-engine`) | `backend/app/ml/aq_anomaly_detection.py` + `air_anomaly.py` | Preserved & Wrapped | Trains on synthetic historical readings; includes insufficient-data fallback |
| Feature Engineering | `backend/app/ml/feature_engineering.py` | Person 2 (`ml-engine`) | `backend/app/ml/feature_engineering.py` | Preserved | Used by Isolation Forest & anomaly engine |
| Geospatial & Wind Math | `backend/app/core/geo.py` | Person 3 (`person3-backend`) | `backend/app/services/geospatial.py` | Preserved & Extended | Retained Haversine, bearing, wind_toward_deg, alignment; added user proximity & coverage |
| Explainable Risk Engine | `backend/app/ml/risk_engine.py` | Person 3 (`person3-backend`) | `backend/app/services/priority_scoring.py` | Preserved & Extended | Retained 0–100 breakdown & banned-phrase guard; unified with Sentinel 1–4 severity |
| Freshness Tracking | `backend/app/core/freshness.py` | Person 3 (`person3-backend`) | `backend/app/services/edition_service.py` | Adapted | Adapted to synthetic simulation tick & data-quality states |
| React + Leaflet Dashboard | `src/**` | Person 4 (`frontend`) | `frontend/src/**` | Integrated & Extended | Moved to `frontend/`, built to `frontend/dist`, served by FastAPI on `:8000` |

---

## 3. Real-Data Dependencies Removed

- **NASA FIRMS** (`firms.py`, external CSV API, `FIRMS_MAP_KEY`) — removed from execution path.
- **OpenAQ** (`openaq.py`, external REST API, `OPENAQ_API_KEY`) — removed from execution path.
- **Open-Meteo** (`weather.py`, external forecast API) — removed from execution path.
- **CPCB / data.gov.in / GDACS / USGS / Supabase** — never introduced from Sentinel; replaced by local SQLite + SQLAlchemy (`backend/app/db/`).
- **External Leaflet Map Tiles (OpenStreetMap)** — replaced in `frontend` with a 100% offline/local SVG & Canvas synthetic map of Nova City (fictional coordinate space, zero internet required).

---

## 4. Sentinel Patterns Adapted

1. **Newspaper-Style Situation Report** (`/`, `/editions/:id`) with headline, severity-ranked feed, change since previous edition, watchlist, and quiet-day mode.
2. **Unified 4-Level Severity Scale** (1: Normal, 2: Elevated, 3: High, 4: Critical) with configurable thresholds and explainable reasons.
3. **Immutable Historical Editions** (`HistoricalEdition`, `EditionSnapshot`) — past editions never mutate when new ticks run.
4. **Incident Detail Pages** (`/incidents/:id`) with timeline, factor breakdown, ML anomaly context, related sensors, and notification history.
5. **Interactive Map with Category Symbols** (`/map`) — distinct markers for sensors, fire hotspots, pollution incidents, anomalies, critical incidents, and residential clusters.
6. **Historical Archive & Trends** (`/archive`, `/analytics`) — daily max level strip, days since Level 3+, recovery metrics.
7. **Source Freshness & Explicit States** (`mock`, `simulated`, `delayed`, `cached`, `unavailable`, `insufficient_data`, `recovered`).
8. **Quiet-Day Reporting** — when no elevated hazards exist, displays synthetic all-clear and monitoring watchlist instead of fabricating incidents.
