"""Incident listing, detail, timeline, notifications, and explanation endpoints."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config import settings
from app.db.database import get_db
from app.db.models import Anomaly, EnvironmentalReading, Incident, Notification, SyntheticSensor

router = APIRouter(prefix="/api/incidents", tags=["Incidents"])


def _serialize_incident(inc: Incident) -> dict:
    return {
        "id": inc.id,
        "title": inc.title,
        "category": inc.category,
        "district_id": inc.district_id,
        "district_name": inc.district_name,
        "neighbourhood": inc.neighbourhood,
        "latitude": inc.latitude,
        "longitude": inc.longitude,
        "severity_level": inc.severity_level,
        "severity_label": inc.severity_label,
        "priority_score": inc.priority_score,
        "status": inc.status,
        "recovery_status": inc.recovery_status,
        "primary_sensor_id": inc.primary_sensor_id,
        "related_sensor_ids": inc.related_sensor_ids or [],
        "factor_breakdown": inc.factor_breakdown or {},
        "explanation": inc.explanation,
        "affected_users_count": inc.affected_users_count,
        "nearest_user_km": inc.nearest_user_km,
        "pm25_peak": inc.pm25_peak,
        "pm10_peak": inc.pm10_peak,
        "wind_alignment": inc.wind_alignment,
        "detected_at": inc.detected_at.isoformat(),
        "updated_at": inc.updated_at.isoformat(),
        "resolved_at": inc.resolved_at.isoformat() if inc.resolved_at else None,
        "data_quality_status": inc.data_quality_status,
    }


@router.get("")
def list_incidents(
    status: Optional[str] = None,
    severity_level: Optional[int] = Query(default=None, ge=1, le=4),
    category: Optional[str] = None,
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    q = db.query(Incident)
    if status:
        q = q.filter(Incident.status == status)
    if severity_level is not None:
        q = q.filter(Incident.severity_level == severity_level)
    if category:
        q = q.filter(Incident.category == category)
    rows = q.order_by(Incident.severity_level.desc(), Incident.priority_score.desc(), Incident.updated_at.desc()).limit(limit).all()
    return {
        "disclosure": settings.DEMO_DISCLOSURE,
        "count": len(rows),
        "incidents": [_serialize_incident(i) for i in rows],
    }


@router.get("/{incident_id}")
def get_incident_detail(incident_id: str, db: Session = Depends(get_db)):
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Simulated incident not found")

    sensor = (
        db.query(SyntheticSensor).filter(SyntheticSensor.id == inc.primary_sensor_id).first()
        if inc.primary_sensor_id
        else None
    )
    readings = (
        db.query(EnvironmentalReading)
        .filter(EnvironmentalReading.sensor_id == inc.primary_sensor_id)
        .order_by(EnvironmentalReading.observation_time.desc())
        .limit(12)
        .all()
        if inc.primary_sensor_id
        else []
    )
    anomalies = (
        db.query(Anomaly)
        .filter(Anomaly.sensor_id == inc.primary_sensor_id)
        .order_by(Anomaly.detected_at.desc())
        .limit(5)
        .all()
        if inc.primary_sensor_id
        else []
    )
    notifs = (
        db.query(Notification)
        .filter(Notification.incident_id == inc.id)
        .order_by(Notification.created_at.desc())
        .limit(20)
        .all()
    )

    return {
        "disclosure": settings.DEMO_DISCLOSURE,
        "incident": _serialize_incident(inc),
        "timeline": inc.timeline or [],
        "primary_sensor": (
            {
                "id": sensor.id,
                "name": sensor.name,
                "district_name": sensor.district_name,
                "neighbourhood": sensor.neighbourhood,
                "operational_status": sensor.operational_status,
                "data_quality_status": sensor.data_quality_status,
            }
            if sensor
            else None
        ),
        "recent_readings": [
            {
                "observation_time": r.observation_time.isoformat(),
                "pm25": r.pm25,
                "pm10": r.pm10,
                "aqi": r.aqi,
                "wind_speed": r.wind_speed,
                "wind_direction": r.wind_direction,
                "data_quality_status": r.data_quality_status,
            }
            for r in reversed(readings)
        ],
        "ml_anomalies": [
            {
                "id": a.id,
                "parameter": a.parameter,
                "measured_value": a.measured_value,
                "anomaly_score": a.anomaly_score,
                "explanation": a.explanation,
                "detected_at": a.detected_at.isoformat(),
            }
            for a in anomalies
        ],
        "notifications_count": len(notifs),
    }


@router.get("/{incident_id}/timeline")
def get_incident_timeline(incident_id: str, db: Session = Depends(get_db)):
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Simulated incident not found")
    return {"incident_id": inc.id, "timeline": inc.timeline or []}


@router.get("/{incident_id}/notifications")
def get_incident_notifications(incident_id: str, db: Session = Depends(get_db)):
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Simulated incident not found")
    notifs = (
        db.query(Notification)
        .filter(Notification.incident_id == incident_id)
        .order_by(Notification.created_at.desc())
        .all()
    )
    return {
        "incident_id": inc.id,
        "count": len(notifs),
        "notifications": [
            {
                "id": n.id,
                "user_id": n.user_id,
                "notification_type": n.notification_type,
                "severity_level": n.severity_level,
                "severity_label": n.severity_label,
                "distance_km": n.distance_km,
                "neighbourhood": n.neighbourhood,
                "message": n.message,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat(),
            }
            for n in notifs
        ],
    }


@router.get("/{incident_id}/explanation")
def get_incident_explanation(incident_id: str, db: Session = Depends(get_db)):
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Simulated incident not found")
    return {
        "incident_id": inc.id,
        "severity_level": inc.severity_level,
        "severity_label": inc.severity_label,
        "priority_score": inc.priority_score,
        "factor_breakdown": inc.factor_breakdown or {},
        "explanation": inc.explanation,
        "disclosure": settings.DEMO_DISCLOSURE,
    }
