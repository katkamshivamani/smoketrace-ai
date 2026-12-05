# SmokeTrace AI — 4-Person Team Implementation & Handover Guide

> **SYNTHETIC DEMO ENVIRONMENT — ALL DATA IS SIMULATED**

## System-Wide End-to-End Flow

```
Synthetic Data Generator (Person 1)
  └─▶ SQLite Persistence (EnvironmentalReading, FireObservation)
        └─▶ ML Pipeline (Person 2: DBSCAN + Isolation Forest)
              └─▶ Geospatial & Wind Alignment (Person 3: Haversine + Bearing)
                    └─▶ Explainable Priority Scoring & 1–4 Severity (Person 3)
                          └─▶ Incident Creation & Immutable Edition Snapshots
                                └─▶ Proximity Notification Engine (dedup/escalation/recovery)
                                      └─▶ WebSocket / REST API → React + Leaflet + Recharts (Person 4)
```

---

## Person 1 — Synthetic Data Engineering
- **Files:** `backend/app/services/mock_environment.py`, `synthetic_data.py`, `simulation_engine.py`, `common.py`, `backend/app/schemas/`
- **What it does:** Defines fictional Nova City (8 districts, 28 neighbourhoods, fictional roads/polygons), seeds 32 sensors, 160 residential users, 30 days of historical readings, 60 fire observations, 24 incidents, and 10 historical editions using deterministic `random.Random(seed)`.
- **Scenarios:** 10 configurable scenarios (`normal`, `gradual_worsening`, `sudden_spike`, `localised_fire`, `multiple_fires`, `high_wind_fire`, `multi_hazard`, `recovery`, `sensor_malfunction`, `missing_delayed`).

## Person 2 — Machine Learning
- **Files:** `backend/app/ml/fire_clustering.py`, `hotspot_clustering.py`, `aq_anomaly_detection.py`, `air_anomaly.py`, `feature_engineering.py`, `fire_analysis.py`, `anomaly_engine.py`
- **Algorithms:**
  - **DBSCAN (`eps_km=3.0`, `min_samples=3`, Haversine metric):** Clusters fire observations into spatial hotspots with centroid, spread_km, and FRP totals.
  - **Isolation Forest (`scikit-learn`):** Trains on synthetic historical PM2.5/PM10 readings with station baselines and time features; returns genuine anomaly scores and baseline-ratio explanations, with `insufficient_data` fallback if `< 5` samples.

## Person 3 — Backend, Geospatial Intelligence, Scoring & Notifications
- **Files:** `backend/app/main.py`, `backend/app/api/*.py`, `backend/app/services/geospatial.py`, `priority_scoring.py`, `notification_engine.py`, `edition_service.py`
- **Priority Scoring (0–100):** Air Quality (30) + Fire Density (20) + Residential Proximity (20) + Wind Alignment (15) + Persistence & Trend (15), mapped to Sentinel 4-level severity (`1 Normal`, `2 Elevated`, `3 High`, `4 Critical`).
- **Proximity Notifications:** Uses Haversine distance from hazardous sensors to all 160 synthetic users within `alert_radius_km`, with incident deduplication, cooldowns, escalation alerts, and recovery alerts.

## Person 4 — Frontend & Dashboard
- **Files:** `frontend/src/App.tsx`, `frontend/src/api/syntheticApi.ts`, `frontend/src/components/Layout.tsx`, `frontend/src/pages/*.tsx`
- **Features:** 100% offline Leaflet map (no external tile servers), Recharts analytics, Sentinel-inspired Situation Report & Quiet-Day mode, Notification Centre with `TRIGGER TEST HAZARD`, Sensor Management, Archive, and Simulation Settings, served from `frontend/dist` by FastAPI on `http://localhost:8000`.

---

## Common Hackathon Judging Questions & Answers

1. **Q: Does this use any real-world APIs or live user data?**  
   **A:** No. All external APIs (FIRMS, OpenAQ, Open-Meteo, Supabase) were removed. Everything runs locally on SQLite with synthetic Nova City data and deterministic seeds.
2. **Q: Are the ML anomaly scores hardcoded?**  
   **A:** No. `IsolationForest` and `DBSCAN` from `scikit-learn` run directly on the generated SQLite records, and return `insufficient_data` if fewer than 5 readings exist.
3. **Q: How do you prevent notification spam during a multi-tick hazard?**  
   **A:** `notification_engine.py` tracks the latest notification per `(incident_id, user_id)` and enforces a cooldown window, only re-notifying on severity escalation or recovery.
4. **Q: How does the map work without internet?**  
   **A:** Leaflet renders local GeoJSON-style polygons, roads, sensors, fires, and coverage circles in Nova City's synthetic coordinate space with zero external tile requests.
