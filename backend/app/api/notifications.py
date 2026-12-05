"""Proximity notification centre & test-hazard trigger endpoints."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import settings
from app.db.database import get_db
from app.db.models import (
    EnvironmentalReading,
    Incident,
    Notification,
    SimulationState,
    SyntheticSensor,
    SyntheticUser,
    UserReadStatus,
)
from app.services.geospatial import find_nearby_users
from app.services.notification_engine import dispatch_incident_notifications
from app.services.priority_scoring import calculate_priority_score
from app.services.simulation_engine import ws_manager
from app.services.synthetic_data import compute_synthetic_aqi

router = APIRouter(prefix="/api/notifications", tags=["Notifications"])


class TestHazardRequest(BaseModel):
    sensor_id: Optional[str] = None
    pm25: float = Field(default=168.0, ge=75.0, le=500.0)
    pm10: float = Field(default=265.0, ge=100.0, le=600.0)
    radius_km: float = Field(default=3.0, ge=0.5, le=5.0)


def _serialize_notification(n: Notification, users_map: dict[str, SyntheticUser], sensors_map: dict[str, SyntheticSensor]) -> dict:
    user = users_map.get(n.user_id)
    sensor = sensors_map.get(n.sensor_id)
    return {
        "id": n.id,
        "user_id": n.user_id,
        "recipient_name": user.display_name if user else n.user_id,
        "vulnerability_group": user.vulnerability_group if user else "general",
        "sensor_id": n.sensor_id,
        "sensor_name": sensor.name if sensor else n.sensor_id,
        "incident_id": n.incident_id,
        "notification_type": n.notification_type,
        "triggering_parameter": n.triggering_parameter,
        "triggering_value": n.triggering_value,
        "severity_level": n.severity_level,
        "severity_label": n.severity_label,
        "distance_km": n.distance_km,
        "neighbourhood": n.neighbourhood,
        "message": n.message,
        "is_read": n.is_read,
        "created_at": n.created_at.isoformat(),
    }


@router.get("")
def list_notifications(
    severity_level: Optional[int] = Query(default=None, ge=1, le=4),
    sensor_id: Optional[str] = None,
    neighbourhood: Optional[str] = None,
    unread_only: bool = False,
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    q = db.query(Notification)
    if severity_level is not None:
        q = q.filter(Notification.severity_level == severity_level)
    if sensor_id:
        q = q.filter(Notification.sensor_id == sensor_id)
    if neighbourhood:
        q = q.filter(Notification.neighbourhood == neighbourhood)
    if unread_only:
        q = q.filter(Notification.is_read == False)  # noqa: E712

    rows = q.order_by(Notification.created_at.desc()).limit(limit).all()
    users_map = {u.id: u for u in db.query(SyntheticUser).all()}
    sensors_map = {s.id: s for s in db.query(SyntheticSensor).all()}
    unread_count = db.query(Notification).filter(Notification.is_read == False).count()  # noqa: E712

    return {
        "disclosure": settings.DEMO_DISCLOSURE,
        "count": len(rows),
        "unread_count": unread_count,
        "notifications": [_serialize_notification(n, users_map, sensors_map) for n in rows],
    }


@router.get("/unread")
def get_unread_notifications(db: Session = Depends(get_db)):
    rows = (
        db.query(Notification)
        .filter(Notification.is_read == False)  # noqa: E712
        .order_by(Notification.created_at.desc())
        .limit(100)
        .all()
    )
    users_map = {u.id: u for u in db.query(SyntheticUser).all()}
    sensors_map = {s.id: s for s in db.query(SyntheticSensor).all()}
    return {
        "disclosure": settings.DEMO_DISCLOSURE,
        "unread_count": len(rows),
        "notifications": [_serialize_notification(n, users_map, sensors_map) for n in rows],
    }


@router.patch("/{notification_id}/read")
def mark_notification_read(notification_id: str, db: Session = Depends(get_db)):
    notif = db.query(Notification).filter(Notification.id == notification_id).first()
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found")
    notif.is_read = True
    existing_status = (
        db.query(UserReadStatus)
        .filter(UserReadStatus.notification_id == notification_id)
        .first()
    )
    if not existing_status:
        db.add(
            UserReadStatus(
                notification_id=notification_id,
                user_id=notif.user_id,
                read_at=datetime.now(timezone.utc),
            )
        )
    db.commit()
    return {"id": notification_id, "is_read": True}


@router.post("/mark-all-read")
def mark_all_notifications_read(db: Session = Depends(get_db)):
    unread = db.query(Notification).filter(Notification.is_read == False).all()  # noqa: E712
    now = datetime.now(timezone.utc)
    for n in unread:
        n.is_read = True
        if not db.query(UserReadStatus).filter(UserReadStatus.notification_id == n.id).first():
            db.add(UserReadStatus(notification_id=n.id, user_id=n.user_id, read_at=now))
    db.commit()
    return {"marked_read": len(unread)}


@router.get("/recipients")
def list_recipients(db: Session = Depends(get_db)):
    users = db.query(SyntheticUser).order_by(SyntheticUser.id).all()
    return {
        "disclosure": settings.DEMO_DISCLOSURE,
        "count": len(users),
        "recipients": [
            {
                "id": u.id,
                "display_name": u.display_name,
                "district_id": u.district_id,
                "neighbourhood": u.neighbourhood,
                "latitude": u.latitude,
                "longitude": u.longitude,
                "alert_radius_km": u.alert_radius_km,
                "vulnerability_group": u.vulnerability_group,
            }
            for u in users
        ],
    }


@router.post("/test-hazard")
async def trigger_test_hazard(body: TestHazardRequest, db: Session = Depends(get_db)):
    """Administrator demo control: inject a synthetic hazardous reading and run proximity notifications."""
    sensor = (
        db.query(SyntheticSensor).filter(SyntheticSensor.id == body.sensor_id).first()
        if body.sensor_id
        else db.query(SyntheticSensor).filter(SyntheticSensor.is_enabled == True).first()  # noqa: E712
    )
    if not sensor:
        raise HTTPException(status_code=404, detail="No active synthetic sensor available")

    now = datetime.now(timezone.utc)
    sim_state = db.query(SimulationState).filter(SimulationState.id == 1).first()
    tick = sim_state.tick_count if sim_state else 0

    # 1. Create hazardous synthetic reading
    rd = EnvironmentalReading(
        id=f"RD-TEST-{uuid.uuid4().hex[:8].upper()}",
        sensor_id=sensor.id,
        district_id=sensor.district_id,
        timestamp=now,
        observation_time=now,
        generated_time=now,
        pm25=body.pm25,
        pm10=body.pm10,
        aqi=compute_synthetic_aqi(body.pm25, body.pm10),
        temperature=31.5,
        humidity=38.0,
        wind_speed=14.2,
        wind_direction=210.0,
        data_quality_status="simulated",
        tick_number=tick,
    )
    db.add(rd)
    sensor.last_reading_at = now
    sensor.data_quality_status = "simulated"

    # 2. Find nearby synthetic users via Haversine
    users = db.query(SyntheticUser).all()
    nearby = find_nearby_users(sensor.latitude, sensor.longitude, users, radius_km=body.radius_km)
    nearest_km = nearby[0]["distance_km"] if nearby else None

    # 3. Calculate explainable priority score
    scoring = calculate_priority_score(
        pm25=body.pm25,
        pm10=body.pm10,
        fire_hotspot_count=2,
        total_frp=45.0,
        nearest_user_km=nearest_km,
        affected_users_count=len(nearby),
        wind_alignment="potentially_aligned",
        wind_speed_kmh=14.2,
        affected_sensors_count=1,
        persistence_ticks=2,
        trend_rising=True,
    )

    # 4. Create genuine backend Incident
    inc = Incident(
        id=f"INC-TEST-{uuid.uuid4().hex[:6].upper()}",
        title=f"Simulated Test Hazard — {sensor.neighbourhood} ({sensor.district_name})",
        category="air_quality",
        district_id=sensor.district_id,
        district_name=sensor.district_name,
        neighbourhood=sensor.neighbourhood,
        latitude=sensor.latitude,
        longitude=sensor.longitude,
        severity_level=scoring["severity_level"],
        severity_label=scoring["severity_label"],
        priority_score=scoring["priority_score"],
        status="active",
        recovery_status="ongoing",
        primary_sensor_id=sensor.id,
        related_sensor_ids=[sensor.id],
        factor_breakdown=scoring["factor_breakdown"],
        explanation=scoring["explanation"],
        timeline=[
            {
                "timestamp": now.isoformat(),
                "event": f"Test hazard triggered (PM2.5 {body.pm25:.1f} µg/m³, {len(nearby)} simulated residents in {body.radius_km} km)",
                "severity_level": scoring["severity_level"],
            }
        ],
        affected_users_count=len(nearby),
        nearest_user_km=nearest_km,
        pm25_peak=body.pm25,
        pm10_peak=body.pm10,
        wind_alignment="potentially_aligned",
        detected_at=now,
        updated_at=now,
        data_quality_status="simulated",
    )
    db.add(inc)
    db.flush()

    # 5. Dispatch notifications to nearby simulated users
    created_notifs = dispatch_incident_notifications(
        db=db,
        incident=inc,
        sensor=sensor,
        triggering_parameter="pm25",
        triggering_value=body.pm25,
        radius_km=body.radius_km,
        force_bypass_cooldown=True,
    )
    db.commit()

    payload = {
        "disclosure": settings.DEMO_DISCLOSURE,
        "incident_id": inc.id,
        "sensor_id": sensor.id,
        "sensor_name": sensor.name,
        "severity_level": inc.severity_level,
        "severity_label": inc.severity_label,
        "priority_score": inc.priority_score,
        "radius_km": body.radius_km,
        "recipients_notified": len(created_notifs),
        "nearby_users_matched": len(nearby),
    }
    await ws_manager.broadcast({"type": "test_hazard", "data": payload})
    return payload


@router.get("/coverage")
def notification_coverage(db: Session = Depends(get_db)):
    active_incs = db.query(Incident).filter(Incident.status == "active").all()
    sim = db.query(SimulationState).filter(SimulationState.id == 1).first()
    radius_km = sim.alert_radius_km if sim else settings.DEFAULT_ALERT_RADIUS_KM
    return {
        "disclosure": settings.DEMO_DISCLOSURE,
        "alert_radius_km": radius_km,
        "coverage_circles": [
            {
                "incident_id": i.id,
                "latitude": i.latitude,
                "longitude": i.longitude,
                "radius_km": radius_km,
                "severity_level": i.severity_level,
                "affected_users_count": i.affected_users_count,
            }
            for i in active_incs
        ],
    }
