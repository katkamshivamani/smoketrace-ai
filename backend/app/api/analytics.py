"""Historical analytics endpoints powering Recharts visualizations."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.config import settings
from app.db.database import get_db
from app.db.models import (
    Anomaly,
    EnvironmentalReading,
    FireObservation,
    Incident,
    Notification,
    SyntheticSensor,
)

router = APIRouter(prefix="/api/analytics", tags=["Analytics"])


@router.get("/trends")
def analytics_trends(
    hours: int = Query(default=720, ge=1, le=2160),  # default 30 days
    db: Session = Depends(get_db),
):
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    readings = (
        db.query(EnvironmentalReading)
        .filter(EnvironmentalReading.observation_time >= cutoff, EnvironmentalReading.pm25.isnot(None))
        .order_by(EnvironmentalReading.observation_time.asc())
        .all()
    )
    fires = (
        db.query(FireObservation)
        .filter(FireObservation.observation_time >= cutoff)
        .all()
    )

    # Group by date/hour bucket
    bucket_fmt = "%Y-%m-%d %H:00" if hours <= 48 else "%Y-%m-%d"
    buckets: dict[str, dict] = defaultdict(lambda: {"pm25": [], "pm10": [], "aqi": [], "fires": 0})

    for r in readings:
        key = r.observation_time.strftime(bucket_fmt)
        if r.pm25 is not None:
            buckets[key]["pm25"].append(r.pm25)
        if r.pm10 is not None:
            buckets[key]["pm10"].append(r.pm10)
        if r.aqi is not None:
            buckets[key]["aqi"].append(r.aqi)

    for f in fires:
        key = f.observation_time.strftime(bucket_fmt)
        buckets[key]["fires"] += 1

    series = []
    for key in sorted(buckets.keys()):
        b = buckets[key]
        series.append(
            {
                "period": key,
                "avg_pm25": round(sum(b["pm25"]) / len(b["pm25"]), 2) if b["pm25"] else None,
                "avg_pm10": round(sum(b["pm10"]) / len(b["pm10"]), 2) if b["pm10"] else None,
                "avg_aqi": round(sum(b["aqi"]) / len(b["aqi"]), 1) if b["aqi"] else None,
                "fire_count": b["fires"],
            }
        )

    return {
        "disclosure": settings.DEMO_DISCLOSURE,
        "hours": hours,
        "points": series,
    }


@router.get("/severity")
def analytics_severity(db: Session = Depends(get_db)):
    incidents = db.query(Incident).all()
    sev_counts = {1: 0, 2: 0, 3: 0, 4: 0}
    district_counts: dict[str, dict] = defaultdict(lambda: {"district": "", "count": 0, "avg_score": []})
    score_buckets = {"0-25": 0, "26-50": 0, "51-75": 0, "76-100": 0}

    for i in incidents:
        sev_counts[i.severity_level] = sev_counts.get(i.severity_level, 0) + 1
        d = district_counts[i.district_name]
        d["district"] = i.district_name
        d["count"] += 1
        d["avg_score"].append(i.priority_score)

        if i.priority_score <= 25:
            score_buckets["0-25"] += 1
        elif i.priority_score <= 50:
            score_buckets["26-50"] += 1
        elif i.priority_score <= 75:
            score_buckets["51-75"] += 1
        else:
            score_buckets["76-100"] += 1

    return {
        "disclosure": settings.DEMO_DISCLOSURE,
        "severity_distribution": [
            {"level": 1, "label": "Normal", "count": sev_counts[1]},
            {"level": 2, "label": "Elevated", "count": sev_counts[2]},
            {"level": 3, "label": "High", "count": sev_counts[3]},
            {"level": 4, "label": "Critical", "count": sev_counts[4]},
        ],
        "priority_distribution": [{"range": k, "count": v} for k, v in score_buckets.items()],
        "district_comparison": [
            {
                "district": v["district"],
                "incident_count": v["count"],
                "avg_priority_score": round(sum(v["avg_score"]) / len(v["avg_score"]), 1),
            }
            for v in sorted(district_counts.values(), key=lambda x: x["count"], reverse=True)
        ],
    }


@router.get("/sensors")
def analytics_sensors(db: Session = Depends(get_db)):
    sensors = {s.id: s for s in db.query(SyntheticSensor).all()}
    anomalies = db.query(Anomaly).all()
    counts: dict[str, int] = defaultdict(int)
    for a in anomalies:
        counts[a.sensor_id] += 1

    return {
        "disclosure": settings.DEMO_DISCLOSURE,
        "sensor_anomalies": [
            {
                "sensor_id": sid,
                "sensor_name": sensors[sid].name if sid in sensors else sid,
                "district_name": sensors[sid].district_name if sid in sensors else "Unknown",
                "anomaly_count": cnt,
            }
            for sid, cnt in sorted(counts.items(), key=lambda x: x[1], reverse=True)[:15]
        ],
    }


@router.get("/notifications")
def analytics_notifications(db: Session = Depends(get_db)):
    notifs = db.query(Notification).all()
    by_type = defaultdict(int)
    by_neighbourhood = defaultdict(int)
    for n in notifs:
        by_type[n.notification_type] += 1
        by_neighbourhood[n.neighbourhood] += 1

    return {
        "disclosure": settings.DEMO_DISCLOSURE,
        "total": len(notifs),
        "by_type": [{"type": k, "count": v} for k, v in by_type.items()],
        "by_neighbourhood": [
            {"neighbourhood": k, "count": v}
            for k, v in sorted(by_neighbourhood.items(), key=lambda x: x[1], reverse=True)[:10]
        ],
    }


@router.get("/recovery")
def analytics_recovery(db: Session = Depends(get_db)):
    resolved = db.query(Incident).filter(Incident.resolved_at.isnot(None)).all()
    durations = []
    for i in resolved:
        det = i.detected_at.replace(tzinfo=timezone.utc) if i.detected_at.tzinfo is None else i.detected_at
        res = i.resolved_at.replace(tzinfo=timezone.utc) if i.resolved_at.tzinfo is None else i.resolved_at
        hours = round(max(0.1, (res - det).total_seconds() / 3600.0), 2)
        durations.append({"incident_id": i.id, "district": i.district_name, "hours_to_recover": hours})

    avg_hours = round(sum(d["hours_to_recover"] for d in durations) / len(durations), 2) if durations else 0.0
    return {
        "disclosure": settings.DEMO_DISCLOSURE,
        "resolved_count": len(durations),
        "avg_recovery_hours": avg_hours,
        "samples": durations[:20],
    }
