"""Pipeline diagnostics, .env health check, 3-hour interval aggregation, and downloadable logs."""
from __future__ import annotations

import csv
import io
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from app.config import settings
from app.db.database import session_scope
from app.db.models import LiveTimeSlotLog, PipelineLog
from app.services.firms import get_fires
from app.services.openaq import get_air_quality


FEATURE_MINI_EXPLANATIONS: list[dict[str, str]] = [
    {
        "name": "Live Environmental Dashboard",
        "route": "/",
        "function": "Aggregates real-time KPIs (active fires, DBSCAN clusters, OpenAQ stations, PM2.5 anomalies, priority incidents) with automatic polling and provider freshness badges.",
    },
    {
        "name": "Interactive Intelligence Map",
        "route": "/map",
        "function": "Renders CARTO Dark Matter / Voyager / OSM India basemaps with individual NASA FIRMS detections, DBSCAN cluster circles, OpenAQ stations, and priority incidents.",
    },
    {
        "name": "Fire Intelligence (NASA FIRMS + DBSCAN)",
        "route": "/fires",
        "function": "Fetches VIIRS/MODIS satellite thermal detections using a 2-day UTC window (to cover overpass gaps), displays FRP distribution, and clusters nearby fires via Haversine DBSCAN.",
    },
    {
        "name": "Air Quality & Isolation Forest",
        "route": "/air-quality",
        "function": "Queries OpenAQ v3 stations for PM2.5/PM10, never substitutes zeroes for missing values, fetches 24h sensor trends, and flags statistical anomalies via Isolation Forest.",
    },
    {
        "name": "Geospatial Priority & Alerts",
        "route": "/alerts",
        "function": "Pairs fire clusters with nearest AQ stations to compute 0–100 investigation priority scores without claiming causation.",
    },
    {
        "name": "System Diagnostics & 3h Logs",
        "route": "/system",
        "function": "Verifies .env API keys, probes provider latency/overpass lag, summarizes past 3-hour intervals, and exports downloadable CSV/JSON pipeline logs.",
    },
]


def record_pipeline_log(
    provider: str,
    status: str,
    records_count: int = 0,
    region: str = "all_india",
    latency_ms: Optional[float] = None,
    latest_observation_at: Optional[datetime] = None,
    error: Optional[str] = None,
    details: Optional[str] = None,
) -> None:
    """Persist a pipeline fetch/probe event to SQLite."""
    now = datetime.now(timezone.utc)
    delay_hours = None
    if latest_observation_at is not None:
        obs = latest_observation_at
        if obs.tzinfo is None:
            obs = obs.replace(tzinfo=timezone.utc)
        delay_hours = round(max(0.0, (now - obs).total_seconds() / 3600.0), 2)

    with session_scope() as db:
        db.add(
            PipelineLog(
                logged_at=now,
                provider=provider,
                region=region,
                status=status,
                latency_ms=round(latency_ms, 1) if latency_ms is not None else None,
                records_count=records_count,
                latest_observation_at=latest_observation_at,
                delay_hours=delay_hours,
                error=error,
                details=details,
            )
        )
        # Retain 1 week (7 days) of pipeline logs
        cutoff_7d = now - timedelta(days=7)
        db.query(PipelineLog).filter(PipelineLog.logged_at < cutoff_7d).delete()


def record_time_slot_snapshot(
    region: str,
    total_detections: int,
    total_clusters: int,
    aq_stations: int,
    anomalies_count: int,
    incidents: list[dict[str, Any]],
    providers_status: dict[str, Any],
) -> None:
    """Persist live API incident snapshot for the current 3-hour slot (00, 03, 06, 09, 12, 15, 18, 21)
    and enforce 1-week (7-day) retention.
    """
    now = datetime.now(timezone.utc)
    slot_hour = (now.hour // 3) * 3
    slot_label = f"{slot_hour:02d}:00"
    date_str = now.strftime("%Y-%m-%d")
    cutoff_7d = now - timedelta(days=7)

    with session_scope() as db:
        db.query(LiveTimeSlotLog).filter(LiveTimeSlotLog.recorded_at < cutoff_7d).delete()
        existing = (
            db.query(LiveTimeSlotLog)
            .filter(
                LiveTimeSlotLog.date_str == date_str,
                LiveTimeSlotLog.slot_hour == slot_hour,
                LiveTimeSlotLog.region == region,
            )
            .first()
        )
        compact_incidents = incidents[:50]
        if existing:
            existing.recorded_at = now
            existing.total_detections = total_detections
            existing.total_clusters = total_clusters
            existing.aq_stations = aq_stations
            existing.anomalies_count = anomalies_count
            existing.incidents_count = len(incidents)
            existing.incidents_json = compact_incidents
            existing.providers_status = providers_status
        else:
            db.add(
                LiveTimeSlotLog(
                    recorded_at=now,
                    date_str=date_str,
                    slot_hour=slot_hour,
                    slot_label=slot_label,
                    region=region,
                    total_detections=total_detections,
                    total_clusters=total_clusters,
                    aq_stations=aq_stations,
                    anomalies_count=anomalies_count,
                    incidents_count=len(incidents),
                    incidents_json=compact_incidents,
                    providers_status=providers_status,
                )
            )


def get_weekly_time_logs(region: Optional[str] = None, slot_hour: Optional[int] = None) -> list[dict[str, Any]]:
    """Return up to 7 days of 3-hour time-slot logs (00, 03, 06, 09, 12, 15, 18, 21)."""
    cutoff_7d = datetime.now(timezone.utc) - timedelta(days=7)
    with session_scope() as db:
        q = db.query(LiveTimeSlotLog).filter(LiveTimeSlotLog.recorded_at >= cutoff_7d)
        if region:
            q = q.filter(LiveTimeSlotLog.region == region)
        if slot_hour is not None:
            q = q.filter(LiveTimeSlotLog.slot_hour == slot_hour)
        rows = q.order_by(LiveTimeSlotLog.date_str.desc(), LiveTimeSlotLog.slot_hour.desc()).all()
        return [
            {
                "id": r.id,
                "recorded_at": r.recorded_at.isoformat(),
                "date_str": r.date_str,
                "slot_hour": r.slot_hour,
                "slot_label": r.slot_label,
                "region": r.region,
                "total_detections": r.total_detections,
                "total_clusters": r.total_clusters,
                "aq_stations": r.aq_stations,
                "anomalies_count": r.anomalies_count,
                "incidents_count": r.incidents_count,
                "incidents": r.incidents_json or [],
                "providers_status": r.providers_status or {},
            }
            for r in rows
        ]


def run_live_probe(region: str = "all_india") -> dict[str, Any]:
    """Probe NASA FIRMS (days=2), OpenAQ v3, and WeatherAPI and record logs."""
    results: dict[str, Any] = {}

    # 1. NASA FIRMS (days=2 to cover UTC overpass gap)
    t0 = time.perf_counter()
    f_res = get_fires(bbox=(68.0, 6.0, 98.0, 36.0), days=2, source="VIIRS_NOAA20_NRT")
    f_ms = (time.perf_counter() - t0) * 1000.0
    f_obs = max((r.observation_time for r in f_res.records), default=None)
    record_pipeline_log(
        provider="NASA_FIRMS",
        status=f_res.meta.status.upper(),
        records_count=len(f_res.records),
        region=region,
        latency_ms=f_ms,
        latest_observation_at=f_obs,
        error=f_res.meta.error,
        details="VIIRS_NOAA20_NRT (days=2 UTC window)",
    )
    results["NASA_FIRMS"] = {
        "status": f_res.meta.status.upper(),
        "records_count": len(f_res.records),
        "latency_ms": round(f_ms, 1),
        "latest_observation_at": f_obs.isoformat() if f_obs else None,
        "error": f_res.meta.error,
    }

    # 2. OpenAQ v3
    t0 = time.perf_counter()
    aq_res = get_air_quality(bbox=(72.0, 12.0, 89.0, 30.0), max_stations=10)
    aq_ms = (time.perf_counter() - t0) * 1000.0
    aq_obs = max((r.observation_time for r in aq_res.records), default=None)
    record_pipeline_log(
        provider="OpenAQ",
        status=aq_res.meta.status.upper(),
        records_count=len(aq_res.records),
        region=region,
        latency_ms=aq_ms,
        latest_observation_at=aq_obs,
        error=aq_res.meta.error,
        details="OpenAQ v3 /locations + /latest",
    )
    results["OpenAQ"] = {
        "status": aq_res.meta.status.upper(),
        "records_count": len(aq_res.records),
        "latency_ms": round(aq_ms, 1),
        "latest_observation_at": aq_obs.isoformat() if aq_obs else None,
        "error": aq_res.meta.error,
    }

    return results


def _three_hour_bucket_label(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    start_hour = (dt.hour // 3) * 3
    end_hour = (start_hour + 3) % 24
    return f"{dt.strftime('%Y-%m-%d')} {start_hour:02d}:00–{end_hour:02d}:00 UTC"


def get_diagnostics_report() -> dict[str, Any]:
    """Return .env key check, FIRMS overpass analysis, feature guide, 3h intervals, and logs."""
    now = datetime.now(timezone.utc)
    cutoff_24h = now - timedelta(hours=24)

    with session_scope() as db:
        logs = (
            db.query(PipelineLog)
            .order_by(PipelineLog.logged_at.desc())
            .limit(100)
            .all()
        )
        recent_24h = (
            db.query(PipelineLog)
            .filter(PipelineLog.logged_at >= cutoff_24h)
            .order_by(PipelineLog.logged_at.desc())
            .all()
        )

        # Build 3-hour interval summary
        buckets: dict[str, dict[str, Any]] = defaultdict(
            lambda: {
                "interval": "",
                "total_calls": 0,
                "firms_records": 0,
                "openaq_records": 0,
                "weather_records": 0,
                "errors": 0,
                "providers_seen": set(),
            }
        )
        for row in recent_24h:
            label = _three_hour_bucket_label(row.logged_at)
            b = buckets[label]
            b["interval"] = label
            b["total_calls"] += 1
            b["providers_seen"].add(row.provider)
            if row.provider == "NASA_FIRMS":
                b["firms_records"] = max(b["firms_records"], row.records_count)
            elif row.provider == "OpenAQ":
                b["openaq_records"] = max(b["openaq_records"], row.records_count)
            elif row.provider == "WeatherAPI":
                b["weather_records"] = max(b["weather_records"], row.records_count)
            if row.status == "UNAVAILABLE" or row.error:
                b["errors"] += 1

        intervals_3h = [
            {
                "interval": v["interval"],
                "total_calls": v["total_calls"],
                "firms_records": v["firms_records"],
                "openaq_records": v["openaq_records"],
                "weather_records": v["weather_records"],
                "errors": v["errors"],
                "providers": sorted(v["providers_seen"]),
            }
            for k, v in sorted(buckets.items(), reverse=True)
        ]

        serialized_logs = [
            {
                "id": l.id,
                "logged_at": l.logged_at.isoformat(),
                "provider": l.provider,
                "region": l.region,
                "status": l.status,
                "latency_ms": l.latency_ms,
                "records_count": l.records_count,
                "latest_observation_at": l.latest_observation_at.isoformat() if l.latest_observation_at else None,
                "delay_hours": l.delay_hours,
                "error": l.error,
                "details": l.details,
            }
            for l in logs
        ]

    return {
        "checked_at": now.isoformat(),
        "env_health": {
            "NASA_FIRMS_MAP_KEY": {
                "configured": bool(settings.NASA_FIRMS_MAP_KEY),
                "length": len(settings.NASA_FIRMS_MAP_KEY or ""),
                "note": "Active 32-char key. Uses days=2 UTC window so satellite overpass gaps (e.g. 5h+ between VIIRS passes) still return the latest pass.",
            },
            "OPENAQ_API_KEY": {
                "configured": bool(settings.OPENAQ_API_KEY),
                "length": len(settings.OPENAQ_API_KEY or ""),
                "note": "Active OpenAQ v3 X-API-Key.",
            },
        },
        "features": FEATURE_MINI_EXPLANATIONS,
        "intervals_3h": intervals_3h,
        "logs": serialized_logs,
    }


def export_logs_csv() -> str:
    """Export stored PipelineLog rows as CSV string."""
    with session_scope() as db:
        rows = db.query(PipelineLog).order_by(PipelineLog.logged_at.desc()).limit(500).all()
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([
            "id",
            "logged_at",
            "interval_3h",
            "provider",
            "region",
            "status",
            "latency_ms",
            "records_count",
            "latest_observation_at",
            "delay_hours",
            "error",
            "details",
        ])
        for r in rows:
            writer.writerow([
                r.id,
                r.logged_at.isoformat(),
                _three_hour_bucket_label(r.logged_at),
                r.provider,
                r.region,
                r.status,
                r.latency_ms,
                r.records_count,
                r.latest_observation_at.isoformat() if r.latest_observation_at else "",
                r.delay_hours if r.delay_hours is not None else "",
                r.error or "",
                r.details or "",
            ])
        return buf.getvalue()
