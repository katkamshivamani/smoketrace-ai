# SmokeTrace AI — API & Data Contracts

> **SYNTHETIC DEMO ENVIRONMENT — ALL DATA IS SIMULATED**

## 1. Conventions
- **Timestamps:** ISO 8601 UTC strings (e.g. `2026-12-05T15:00:00+00:00`).
- **Missing Values:** Never converted to `0.0`. Represented as `null` with explicit `data_quality_status` (`simulated`, `delayed`, `cached`, `unavailable`, `insufficient_data`, `recovered`, `mock`).
- **Wind Direction:** `wind_direction` is meteorological degrees **FROM** which wind blows (0–360°); `wind_toward_deg = (wind_direction + 180) % 360`.
- **Severity Scale (1–4):** `1 = Normal`, `2 = Elevated`, `3 = High`, `4 = Critical`.

## 2. Endpoint Inventory

### Health
- `GET /api/health` — Service health, disclosure, SQLite status, registered sensor count.
- `GET /api/health/modules` — Status of Person 1–4 integrated modules.

### Simulation
- `GET /api/simulation/status` — Current simulation state, scenario, seed, tick count, available scenarios.
- `POST /api/simulation/start` | `pause` | `resume` | `stop` — Lifecycle transitions.
- `POST /api/simulation/reset?seed=42` — Resets SQLite synthetic database deterministically.
- `POST /api/simulation/tick` — Advances simulation by one tick synchronously.
- `POST /api/simulation/scenario` — Sets scenario, intensity, speed, tick interval, or alert radius.
- `POST /api/simulation/seed` — Updates random seed (with optional data reset).

### Synthetic Data & Sensor Management
- `GET /api/data/overview` — KPI summary (active/severe incidents, sensors reporting, avg PM2.5/PM10, ML anomalies, fires).
- `GET /api/data/readings` — Synthetic `EnvironmentalReading` records (`sensor_id`, `district_id`, `limit`).
- `GET /api/data/sensors` & `GET /api/sensors` — All fictional sensors with latest reading.
- `POST /api/sensors` — Create new fictional sensor.
- `PATCH /api/sensors/{sensor_id}` — Update status (`active`, `malfunction`, `delayed`, `disabled`).
- `GET /api/sensors/{sensor_id}/history` — Sensor historical PM2.5/PM10/AQI time series.
- `GET /api/data/fire-observations` — Fictional fire hotspot records.
- `GET /api/data/environment` — Fictional Nova City districts, polygons, and roads.

### Machine Learning
- `GET /api/ml/hotspots` & `POST /api/ml/hotspots/cluster` — DBSCAN Haversine hotspot clustering.
- `GET /api/ml/anomalies` & `POST /api/ml/anomalies/detect` — Isolation Forest AQ anomaly detection.
- `GET /api/ml/status` — Model readiness, sample counts, insufficient-data flag.

### Incidents & Scoring
- `GET /api/incidents` — Severity-ranked incidents (`status`, `severity_level`, `category`).
- `GET /api/incidents/{id}` — Full detail with timeline, sensor readings, ML anomalies, notifications.
- `GET /api/incidents/{id}/timeline` | `notifications` | `explanation`
- `GET /api/scoring/summary` & `POST /api/scoring/calculate` — Explainable 0–100 priority scoring.

### Notifications
- `GET /api/notifications` & `GET /api/notifications/unread` — Filterable notification feed.
- `PATCH /api/notifications/{id}/read` & `POST /api/notifications/mark-all-read`
- `GET /api/notifications/recipients` — All 160+ fictional residential profiles.
- `POST /api/notifications/test-hazard` — Injects hazardous reading, runs Haversine proximity, creates incident & notifications.
- `GET /api/notifications/coverage` — Active alert radius coverage circles.

### Editions, Archive, Analytics & Map
- `GET /api/editions` | `/api/editions/latest` | `/api/editions/{id}` — Immutable situation reports.
- `GET /api/archive` | `/api/archive/summary` — Historical incidents & editions.
- `GET /api/analytics/trends` | `severity` | `sensors` | `notifications` | `recovery`
- `GET /api/map/overview` | `sensors` | `incidents` | `users` | `coverage`
- `WS /api/ws/simulation` & `GET /api/stream/simulation` — Real-time updates.
