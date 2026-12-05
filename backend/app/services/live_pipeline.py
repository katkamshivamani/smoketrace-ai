"""Live environmental intelligence pipeline orchestrating NASA FIRMS, OpenAQ v3,
Open-Meteo, DBSCAN clustering, Isolation Forest anomaly detection, and geospatial
incident priority scoring.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any, Optional

from app.config import settings
from app.ml.aq_anomaly_detection import MIN_HISTORICAL_SAMPLES, detect_air_quality_anomalies
from app.ml.fire_clustering import detect_fire_clusters
from app.services.common import safe_http_get
from app.services.diagnostics_log import record_time_slot_snapshot
from app.services.firms import get_fires
from app.services.geospatial import evaluate_wind_alignment, haversine_km
from app.services.openaq import get_air_quality, normalize_parameter_name
from app.services.priority_scoring import calculate_priority_score
from app.services.weather import get_weather


REGIONS: dict[str, dict[str, Any]] = {
    "all_india": {
        "id": "all_india",
        "name": "All India",
        "bbox": (68.0, 6.0, 98.0, 36.0),
        "center": (22.50, 79.00),
        "weather_points": [
            (28.61, 77.21),
            (19.08, 72.88),
            (22.72, 75.86),
            (22.57, 88.36),
            (12.97, 77.59),
            (17.39, 78.49),
        ],
    },
    "north": {
        "id": "north",
        "name": "North India (Delhi-NCR / Punjab)",
        "bbox": (74.0, 27.5, 79.5, 32.0),
        "center": (28.61, 77.21),
        "weather_points": [(28.61, 77.21), (30.73, 76.78)],
    },
    "west": {
        "id": "west",
        "name": "West India (Maharashtra / Gujarat)",
        "bbox": (70.0, 18.0, 76.5, 24.5),
        "center": (19.08, 72.88),
        "weather_points": [(19.08, 72.88), (23.02, 72.57)],
    },
    "central": {
        "id": "central",
        "name": "Central India (MP / Chhattisgarh)",
        "bbox": (75.0, 20.5, 83.5, 25.5),
        "center": (22.72, 75.86),
        "weather_points": [(22.72, 75.86), (23.26, 77.41)],
    },
    "east": {
        "id": "east",
        "name": "East India (Bengal / Odisha)",
        "bbox": (83.5, 19.5, 89.5, 26.0),
        "center": (22.57, 88.36),
        "weather_points": [(22.57, 88.36), (20.30, 85.82)],
    },
    "south": {
        "id": "south",
        "name": "South India (Karnataka / Telangana)",
        "bbox": (74.5, 11.5, 81.0, 18.5),
        "center": (12.97, 77.59),
        "weather_points": [(12.97, 77.59), (17.39, 78.49)],
    },
}


def resolve_region(region_id: str = "all_india", bbox_str: Optional[str] = None) -> tuple[str, tuple[float, float, float, float], list[tuple[float, float]]]:
    reg = REGIONS.get(region_id, REGIONS["all_india"])
    bbox = reg["bbox"]
    if bbox_str:
        try:
            parts = [float(x.strip()) for x in bbox_str.split(",")]
            if len(parts) == 4:
                bbox = (parts[0], parts[1], parts[2], parts[3])
        except ValueError:
            pass
    return reg["id"], bbox, reg["weather_points"]


def _meta_status_label(status: str) -> str:
    return {
        "live": "LIVE",
        "delayed": "DELAYED",
        "cached": "STALE",
        "unavailable": "UNAVAILABLE",
        "mock": "UNAVAILABLE",
    }.get(status, status.upper())


def fetch_live_fires_and_clusters(
    region: str = "all_india",
    source: str = "VIIRS_NOAA20_NRT",
    days: int = 2,
    bbox_str: Optional[str] = None,
) -> dict[str, Any]:
    """Fetch live NASA FIRMS detections and group them using Person 2's DBSCAN."""
    reg_id, bbox, _ = resolve_region(region, bbox_str)
    if not settings.NASA_FIRMS_MAP_KEY:
        return {
            "provider": "NASA_FIRMS",
            "status": "UNAVAILABLE",
            "error": "NASA_FIRMS_MAP_KEY is not configured in backend environment.",
            "detections": [],
            "clusters": [],
            "meta": {"status": "unavailable", "fetched_at": datetime.now(timezone.utc).isoformat()},
        }

    res = get_fires(bbox=bbox, days=days, source=source)
    detections = [
        {
            "id": f"FIRMS-{idx}-{r.latitude:.4f}-{r.longitude:.4f}",
            "source": r.source,
            "satellite": r.satellite,
            "instrument": r.instrument,
            "latitude": r.latitude,
            "longitude": r.longitude,
            "frp": r.frp,
            "confidence": r.confidence,
            "daynight": r.daynight,
            "observation_time": r.observation_time.isoformat(),
        }
        for idx, r in enumerate(res.records)
    ]

    clusters: list[dict[str, Any]] = []
    if detections:
        dbscan_out = detect_fire_clusters(detections, eps_km=5.0, min_samples=2)
        clusters = dbscan_out.get("clusters", [])
        det_with_cluster = dbscan_out.get("detections", [])
        for i, d in enumerate(det_with_cluster):
            if i < len(detections):
                detections[i]["cluster_id"] = d.get("cluster_id")

    latest_obs = max((r.observation_time for r in res.records), default=None)
    return {
        "provider": "NASA_FIRMS",
        "region": reg_id,
        "bbox": bbox,
        "source": source,
        "status": _meta_status_label(res.meta.status),
        "raw_status": res.meta.status,
        "error": res.meta.error,
        "warnings": res.meta.warnings,
        "last_fetched_at": res.meta.fetched_at.isoformat(),
        "latest_observation_at": latest_obs.isoformat() if latest_obs else None,
        "total_detections": len(detections),
        "total_clusters": len(clusters),
        "detections": detections[:500],
        "clusters": clusters,
    }


def fetch_live_air_quality(
    region: str = "all_india",
    bbox_str: Optional[str] = None,
) -> dict[str, Any]:
    """Fetch live OpenAQ v3 stations & PM2.5/PM10 measurements and run Isolation Forest."""
    reg_id, bbox, _ = resolve_region(region, bbox_str)
    if not settings.OPENAQ_API_KEY:
        return {
            "provider": "OpenAQ",
            "status": "UNAVAILABLE",
            "error": "OPENAQ_API_KEY is not configured in backend environment.",
            "stations": [],
            "anomalies": [],
            "ml_status": "unavailable",
        }

    # For all_india, query central/urban sub-bbox; cap to 12 stations for fast responsive dashboard
    query_bbox = bbox if reg_id != "all_india" else (72.0, 12.0, 89.0, 30.0)
    res = get_air_quality(bbox=query_bbox, max_stations=12)

    # Group measurements by station_id without fabricating missing PM2.5/PM10
    stations_map: dict[str, dict[str, Any]] = {}
    ml_records: list[dict[str, Any]] = []
    for r in res.records:
        st = stations_map.setdefault(
            r.station_id,
            {
                "station_id": r.station_id,
                "station_name": r.station_name,
                "latitude": r.latitude,
                "longitude": r.longitude,
                "pm25": None,
                "pm25_unit": None,
                "pm25_sensor_id": None,
                "pm10": None,
                "pm10_unit": None,
                "pm10_sensor_id": None,
                "observation_time": r.observation_time.isoformat(),
                "freshness": "LIVE",
                "anomaly_status": "insufficient_data",
                "anomaly_score": None,
                "anomaly_explanation": None,
            },
        )
        sid = (r.raw or {}).get("sensorsId")
        if r.parameter == "pm25":
            st["pm25"] = r.value
            st["pm25_unit"] = r.unit
            st["pm25_sensor_id"] = sid
        elif r.parameter == "pm10":
            st["pm10"] = r.value
            st["pm10_unit"] = r.unit
            st["pm10_sensor_id"] = sid
        if r.observation_time.isoformat() > st["observation_time"]:
            st["observation_time"] = r.observation_time.isoformat()

        ml_records.append(
            {
                "station_id": r.station_id,
                "latitude": r.latitude,
                "longitude": r.longitude,
                "parameter": r.parameter,
                "value": r.value,
                "unit": r.unit,
                "observation_time": r.observation_time.isoformat(),
            }
        )

    # Run Isolation Forest only if sufficient samples exist
    ml_status = "insufficient_data"
    flagged_anomalies: list[dict[str, Any]] = []
    if len(ml_records) >= MIN_HISTORICAL_SAMPLES:
        ml_out = detect_air_quality_anomalies(
            historical_data=ml_records,
            current_data=ml_records,
            contamination=0.15,
            random_state=42,
        )
        ml_status = ml_out.get("summary", {}).get("execution_mode", "on_the_fly_model")
        for a in ml_out.get("anomalies", []):
            sid = a.get("station_id")
            if sid in stations_map:
                is_anom = a.get("anomaly_label") == -1
                if is_anom:
                    stations_map[sid]["anomaly_status"] = "anomalous"
                    stations_map[sid]["anomaly_score"] = a.get("anomaly_score")
                    stations_map[sid]["anomaly_explanation"] = a.get("explanation")
                    flagged_anomalies.append(a)
                elif stations_map[sid]["anomaly_status"] != "anomalous":
                    stations_map[sid]["anomaly_status"] = "normal"
                    stations_map[sid]["anomaly_score"] = a.get("anomaly_score")

    stations = list(stations_map.values())
    latest_obs = max((r.observation_time for r in res.records), default=None)
    return {
        "provider": "OpenAQ",
        "region": reg_id,
        "status": _meta_status_label(res.meta.status),
        "raw_status": res.meta.status,
        "error": res.meta.error,
        "warnings": res.meta.warnings,
        "last_fetched_at": res.meta.fetched_at.isoformat(),
        "latest_observation_at": latest_obs.isoformat() if latest_obs else None,
        "station_count": len(stations),
        "anomaly_count": len(flagged_anomalies),
        "ml_status": ml_status,
        "stations": stations,
        "anomalies": flagged_anomalies,
    }


def fetch_station_trend(sensor_id: int, limit: int = 24) -> dict[str, Any]:
    """Fetch real historical measurements from OpenAQ v3 /sensors/{sensor_id}/measurements."""
    if not settings.OPENAQ_API_KEY:
        return {"status": "unavailable", "measurements": [], "error": "OPENAQ_API_KEY missing"}
    url = f"https://api.openaq.org/v3/sensors/{sensor_id}/measurements"
    headers = {"X-API-Key": settings.OPENAQ_API_KEY}
    resp, err = safe_http_get(url, params={"limit": limit}, headers=headers)
    if err or not resp or resp.status_code != 200:
        return {"status": "unavailable", "measurements": [], "error": err or "OpenAQ trend fetch failed"}

    results = resp.json().get("results", [])
    points = []
    for item in results:
        val = item.get("value")
        period = item.get("period") or {}
        dt_from = (period.get("datetimeFrom") or {}).get("utc")
        param = normalize_parameter_name((item.get("parameter") or {}).get("name"))
        if val is not None and dt_from:
            points.append({"observation_time": dt_from, "value": val, "parameter": param or "pm"})
    points.sort(key=lambda x: x["observation_time"])
    return {
        "status": "live" if points else "insufficient_data",
        "sensor_id": sensor_id,
        "count": len(points),
        "measurements": points,
    }


def fetch_live_weather(region: str = "all_india") -> dict[str, Any]:
    """Fetch live WeatherAPI.com weather, wind, gusts, and forecast for region points."""
    reg_id, _, points = resolve_region(region)
    res = get_weather(points=points)
    records = []
    for r in res.records:
        raw = r.raw or {}
        records.append(
            {
                "location_name": raw.get("location_name"),
                "region_name": raw.get("region"),
                "latitude": r.latitude,
                "longitude": r.longitude,
                "temperature_2m": r.temperature_2m,
                "relative_humidity_2m": raw.get("relative_humidity_2m"),
                "wind_speed_10m": r.wind_speed_10m,
                "wind_direction_10m": r.wind_direction_10m,
                "wind_dir_compass": raw.get("wind_dir_compass"),
                "wind_gusts_kph": raw.get("wind_gusts_kph"),
                "wind_toward_deg": r.wind_toward_deg,
                "precipitation": r.precipitation,
                "cloud_cover": raw.get("cloud_cover"),
                "condition_text": raw.get("condition_text"),
                "forecast": raw.get("forecast"),
                "observation_time": r.observation_time.isoformat(),
                "source": "WeatherAPI.com (Forecast & Current)",
            }
        )
    latest_obs = max((r.observation_time for r in res.records), default=None)
    return {
        "provider": "WeatherAPI",
        "attribution": "Powered by WeatherAPI.com",
        "attribution_url": "https://www.weatherapi.com/",
        "region": reg_id,
        "status": _meta_status_label(res.meta.status),
        "raw_status": res.meta.status,
        "error": res.meta.error,
        "last_fetched_at": res.meta.fetched_at.isoformat(),
        "latest_observation_at": latest_obs.isoformat() if latest_obs else None,
        "records": records,
    }


def compute_live_incidents_and_alerts(
    region: str = "all_india",
    source: str = "VIIRS_NOAA20_NRT",
) -> dict[str, Any]:
    """Combine live FIRMS clusters, OpenAQ stations, and Open-Meteo wind into
    explainable investigation-priority incidents and alerts (never claiming causation).
    """
    with ThreadPoolExecutor(max_workers=3) as pool:
        f_fut = pool.submit(fetch_live_fires_and_clusters, region, source, 2)
        aq_fut = pool.submit(fetch_live_air_quality, region)
        w_fut = pool.submit(fetch_live_weather, region)
        fires_data = f_fut.result()
        aq_data = aq_fut.result()
        weather_data = w_fut.result()

    clusters = fires_data.get("clusters", [])
    stations = aq_data.get("stations", [])
    weather_pts = weather_data.get("records", [])

    incidents: list[dict[str, Any]] = []
    alerts: list[dict[str, Any]] = []

    # Pair each fire cluster with nearest AQ station (within 150 km) and nearest weather point
    for cl in clusters:
        c_lat = cl["centroid_latitude"]
        c_lon = cl["centroid_longitude"]

        nearest_st = None
        nearest_dist = None
        for st in stations:
            d = haversine_km(c_lat, c_lon, st["latitude"], st["longitude"])
            if nearest_dist is None or d < nearest_dist:
                nearest_dist = d
                nearest_st = st

        nearest_w = None
        if weather_pts:
            nearest_w = min(
                weather_pts,
                key=lambda w: haversine_km(c_lat, c_lon, w["latitude"], w["longitude"]),
            )

        wind_info = {"alignment": "unknown", "angle_diff_deg": None}
        if nearest_st and nearest_w:
            wind_info = evaluate_wind_alignment(
                source_lat=c_lat,
                source_lon=c_lon,
                target_lat=nearest_st["latitude"],
                target_lon=nearest_st["longitude"],
                wind_from_deg=nearest_w.get("wind_direction_10m"),
                wind_speed_kmh=nearest_w.get("wind_speed_10m"),
            )

        has_nearby_aq = nearest_st is not None and nearest_dist is not None and nearest_dist <= 150.0
        pm25_val = nearest_st.get("pm25") if has_nearby_aq else None
        pm10_val = nearest_st.get("pm10") if has_nearby_aq else None

        scoring = calculate_priority_score(
            pm25=pm25_val,
            pm10=pm10_val,
            fire_hotspot_count=cl.get("detection_count", 1),
            total_frp=cl.get("maximum_frp") or 0.0,
            wind_alignment=wind_info["alignment"],
            wind_speed_kmh=nearest_w.get("wind_speed_10m") if nearest_w else None,
            affected_sensors_count=1 if has_nearby_aq else 0,
        )

        inc_id = f"LIVE-CL-{cl['cluster_id']}"
        coverage_note = (
            f"Nearest AQ station: {nearest_st['station_name']} ({nearest_dist:.1f} km away)."
            if has_nearby_aq
            else "Insufficient air-quality monitoring coverage within 150 km."
        )
        inc = {
            "id": inc_id,
            "latitude": c_lat,
            "longitude": c_lon,
            "cluster_id": cl["cluster_id"],
            "detection_count": cl["detection_count"],
            "maximum_frp": cl.get("maximum_frp"),
            "fire_observation_time": cl.get("last_observation_time"),
            "nearest_station": nearest_st if has_nearby_aq else None,
            "distance_km": round(nearest_dist, 2) if has_nearby_aq and nearest_dist is not None else None,
            "pm25": pm25_val,
            "pm10": pm10_val,
            "anomaly_status": nearest_st.get("anomaly_status") if has_nearby_aq else "insufficient_coverage",
            "wind_speed_10m": nearest_w.get("wind_speed_10m") if nearest_w else None,
            "wind_direction_10m": nearest_w.get("wind_direction_10m") if nearest_w else None,
            "wind_alignment": wind_info["alignment"],
            "priority_score": scoring["priority_score"],
            "severity_level": scoring["severity_level"],
            "severity_label": scoring["severity_label"],
            "factor_breakdown": scoring["factor_breakdown"],
            "coverage_note": coverage_note,
            "explanation": (
                f"Potential relationship detected. Further investigation required. "
                f"DBSCAN Cluster #{cl['cluster_id']} ({cl['detection_count']} detections). {coverage_note}"
            ),
            "freshness": {
                "firms": fires_data["status"],
                "openaq": aq_data["status"],
                "open_meteo": weather_data["status"],
            },
        }
        incidents.append(inc)

        if scoring["severity_level"] >= 3:
            alerts.append(
                {
                    "id": f"ALT-{inc_id}",
                    "category": "High-priority investigation",
                    "location": f"{c_lat:.3f}, {c_lon:.3f}",
                    "data_source": "NASA FIRMS + OpenAQ + Open-Meteo",
                    "observation_time": cl.get("last_observation_time"),
                    "priority": scoring["severity_label"],
                    "severity_level": scoring["severity_level"],
                    "explanation": inc["explanation"],
                }
            )
        elif not has_nearby_aq:
            alerts.append(
                {
                    "id": f"ALT-COV-{inc_id}",
                    "category": "Insufficient monitoring coverage",
                    "location": f"{c_lat:.3f}, {c_lon:.3f}",
                    "data_source": "NASA FIRMS / OpenAQ",
                    "observation_time": cl.get("last_observation_time"),
                    "priority": "Elevated",
                    "severity_level": 2,
                    "explanation": "Insufficient air-quality monitoring coverage near detected fire hotspot cluster.",
                }
            )

    # Also add AQ anomaly alerts
    for a in aq_data.get("anomalies", []):
        alerts.append(
            {
                "id": f"ALT-AQ-{a['station_id']}-{a['parameter']}",
                "category": "Air-quality anomaly",
                "location": f"{a['latitude']:.3f}, {a['longitude']:.3f} ({a['station_id']})",
                "data_source": "OpenAQ v3 + Isolation Forest",
                "observation_time": a.get("observation_time"),
                "priority": "High",
                "severity_level": 3,
                "explanation": f"Potential relationship detected. Further investigation required. {a.get('explanation', '')}",
            }
        )

    # Provider unavailable alerts
    for p_data in (fires_data, aq_data, weather_data):
        if p_data.get("status") == "UNAVAILABLE":
            alerts.append(
                {
                    "id": f"ALT-PROV-{p_data['provider']}",
                    "category": "Data provider unavailable",
                    "location": region,
                    "data_source": p_data["provider"],
                    "observation_time": p_data.get("last_fetched_at"),
                    "priority": "High",
                    "severity_level": 3,
                    "explanation": p_data.get("error") or f"{p_data['provider']} is currently unavailable.",
                }
            )

    incidents.sort(key=lambda x: x["priority_score"], reverse=True)
    record_time_slot_snapshot(
        region=region,
        total_detections=fires_data.get("total_detections", 0),
        total_clusters=fires_data.get("total_clusters", 0),
        aq_stations=aq_data.get("station_count", 0),
        anomalies_count=aq_data.get("anomaly_count", 0),
        incidents=incidents,
        providers_status={
            "NASA_FIRMS": fires_data.get("status"),
            "OpenAQ": aq_data.get("status"),
        },
    )
    return {
        "region": region,
        "fires": fires_data,
        "air_quality": aq_data,
        "weather": weather_data,
        "incidents": incidents,
        "alerts": alerts,
    }
