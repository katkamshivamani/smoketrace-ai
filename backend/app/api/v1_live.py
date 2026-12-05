"""Live /api/v1/* endpoints powered by NASA FIRMS, OpenAQ v3, and Open-Meteo."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse, Response

from app.config import settings
from app.services.diagnostics_log import export_logs_csv, get_diagnostics_report, get_weekly_time_logs, run_live_probe
from app.services.live_pipeline import (
    REGIONS,
    compute_live_incidents_and_alerts,
    fetch_live_air_quality,
    fetch_live_fires_and_clusters,
    fetch_live_weather,
    fetch_station_trend,
)

router = APIRouter(prefix="/api/v1", tags=["Live Data v1"])


@router.get("/regions")
def list_regions():
    return {
        "regions": [
            {"id": r["id"], "name": r["name"], "bbox": r["bbox"], "center": r["center"]}
            for r in REGIONS.values()
        ]
    }


@router.get("/dashboard/summary")
def v1_dashboard_summary(
    region: str = Query(default="all_india"),
    source: str = Query(default="VIIRS_NOAA20_NRT"),
):
    bundle = compute_live_incidents_and_alerts(region=region, source=source)
    fires = bundle["fires"]
    aq = bundle["air_quality"]
    weather = bundle["weather"]
    incidents = bundle["incidents"]
    alerts = bundle["alerts"]

    return {
        "region": region,
        "refreshed_at": datetime.now(timezone.utc).isoformat(),
        "kpis": {
            "active_fire_detections": fires.get("total_detections", 0),
            "detected_fire_clusters": fires.get("total_clusters", 0),
            "available_aq_stations": aq.get("station_count", 0),
            "pm25_anomaly_count": aq.get("anomaly_count", 0),
            "investigation_priority_incidents": len([i for i in incidents if i["severity_level"] >= 3]),
        },
        "providers": {
            "nasa_firms": {
                "status": fires.get("status"),
                "last_fetched_at": fires.get("last_fetched_at"),
                "latest_observation_at": fires.get("latest_observation_at"),
                "error": fires.get("error"),
            },
            "openaq": {
                "status": aq.get("status"),
                "last_fetched_at": aq.get("last_fetched_at"),
                "latest_observation_at": aq.get("latest_observation_at"),
                "ml_status": aq.get("ml_status"),
                "error": aq.get("error"),
            },
            "weather_api": {
                "status": weather.get("status"),
                "last_fetched_at": weather.get("last_fetched_at"),
                "latest_observation_at": weather.get("latest_observation_at"),
                "attribution": weather.get("attribution"),
                "attribution_url": weather.get("attribution_url"),
                "error": weather.get("error"),
            },
        },
        "incidents": incidents,
        "alerts": alerts,
    }


@router.get("/fires")
def v1_fires(
    region: str = Query(default="all_india"),
    source: str = Query(default="VIIRS_NOAA20_NRT"),
    days: int = Query(default=2, ge=1, le=5),
    bbox: Optional[str] = None,
):
    return fetch_live_fires_and_clusters(region=region, source=source, days=days, bbox_str=bbox)


@router.get("/hotspots")
def v1_hotspots(
    region: str = Query(default="all_india"),
    source: str = Query(default="VIIRS_NOAA20_NRT"),
):
    data = fetch_live_fires_and_clusters(region=region, source=source, days=2)
    return {
        "provider": "NASA_FIRMS + DBSCAN",
        "region": region,
        "status": data.get("status"),
        "last_fetched_at": data.get("last_fetched_at"),
        "latest_observation_at": data.get("latest_observation_at"),
        "clusters": data.get("clusters", []),
        "total_clusters": data.get("total_clusters", 0),
    }


@router.get("/air-quality")
def v1_air_quality(
    region: str = Query(default="all_india"),
    bbox: Optional[str] = None,
):
    return fetch_live_air_quality(region=region, bbox_str=bbox)


@router.get("/air-quality/sensors/{sensor_id}/trend")
def v1_air_quality_trend(sensor_id: int, limit: int = Query(default=24, ge=5, le=100)):
    return fetch_station_trend(sensor_id=sensor_id, limit=limit)


@router.get("/weather")
def v1_weather(region: str = Query(default="all_india")):
    return fetch_live_weather(region=region)


@router.get("/incidents")
def v1_incidents(
    region: str = Query(default="all_india"),
    source: str = Query(default="VIIRS_NOAA20_NRT"),
):
    bundle = compute_live_incidents_and_alerts(region=region, source=source)
    return {
        "region": region,
        "count": len(bundle["incidents"]),
        "incidents": bundle["incidents"],
    }


@router.get("/alerts")
def v1_alerts(
    region: str = Query(default="all_india"),
    source: str = Query(default="VIIRS_NOAA20_NRT"),
):
    bundle = compute_live_incidents_and_alerts(region=region, source=source)
    return {
        "region": region,
        "count": len(bundle["alerts"]),
        "alerts": bundle["alerts"],
    }


@router.get("/data-status")
def v1_data_status(region: str = Query(default="all_india")):
    fires = fetch_live_fires_and_clusters(region=region)
    aq = fetch_live_air_quality(region=region)
    weather = fetch_live_weather(region=region)
    return {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "keys_configured": {
            "NASA_FIRMS_MAP_KEY": bool(settings.NASA_FIRMS_MAP_KEY),
            "OPENAQ_API_KEY": bool(settings.OPENAQ_API_KEY),
            "WEATHERAPI_KEY": bool(settings.WEATHERAPI_KEY),
        },
        "providers": {
            "NASA_FIRMS": {
                "status": fires.get("status"),
                "last_fetched_at": fires.get("last_fetched_at"),
                "latest_observation_at": fires.get("latest_observation_at"),
                "error": fires.get("error"),
            },
            "OpenAQ": {
                "status": aq.get("status"),
                "last_fetched_at": aq.get("last_fetched_at"),
                "latest_observation_at": aq.get("latest_observation_at"),
                "ml_status": aq.get("ml_status"),
                "error": aq.get("error"),
            },
            "WeatherAPI": {
                "status": weather.get("status"),
                "last_fetched_at": weather.get("last_fetched_at"),
                "latest_observation_at": weather.get("latest_observation_at"),
                "attribution": "Powered by WeatherAPI.com",
                "attribution_url": "https://www.weatherapi.com/",
                "error": weather.get("error"),
            },
        },
    }


@router.get("/diagnostics")
def v1_diagnostics():
    """Return .env API key health, feature mini-explanations, 3-hour intervals, and logs."""
    return get_diagnostics_report()


@router.get("/time-logs")
def v1_time_logs(
    region: Optional[str] = None,
    slot_hour: Optional[int] = Query(default=None, ge=0, le=21),
):
    """Return 1-week (7-day) live incident snapshots at 3-hour slots (00, 03, 06, 09, 12, 15, 18, 21)."""
    return {
        "retention_days": 7,
        "slots": [0, 3, 6, 9, 12, 15, 18, 21],
        "logs": get_weekly_time_logs(region=region, slot_hour=slot_hour),
    }


@router.post("/diagnostics/probe")
def v1_diagnostics_probe(region: str = Query(default="all_india")):
    """Run an on-demand live probe of NASA FIRMS, OpenAQ, and WeatherAPI and store log."""
    probe = run_live_probe(region=region)
    report = get_diagnostics_report()
    return {"probe": probe, **report}


@router.get("/logs/download")
def v1_download_logs(format: str = Query(default="csv", pattern="^(csv|json)$")):
    """Download pipeline & 3-hour interval logs as CSV or JSON."""
    if format == "json":
        report = get_diagnostics_report()
        return JSONResponse(
            content={"intervals_3h": report["intervals_3h"], "logs": report["logs"]},
            headers={"Content-Disposition": 'attachment; filename="smoketrace_pipeline_log.json"'},
        )
    csv_text = export_logs_csv()
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="smoketrace_pipeline_log.csv"'},
    )
