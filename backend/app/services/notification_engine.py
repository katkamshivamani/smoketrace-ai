"""Automated nearest-user proximity notification engine with deduplication & recovery."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.config import settings
from app.db.models import Incident, Notification, SyntheticSensor, SyntheticUser
from app.services.geospatial import find_nearby_users


def dispatch_incident_notifications(
    db: Session,
    incident: Incident,
    sensor: SyntheticSensor,
    triggering_parameter: str,
    triggering_value: float,
    radius_km: float = 3.0,
    cooldown_seconds: int = settings.NOTIFICATION_COOLDOWN_SECONDS,
    force_bypass_cooldown: bool = False,
) -> list[Notification]:
    """Identify nearby synthetic users via Haversine and generate deduplicated notifications."""
    if incident.severity_level < 3 and not force_bypass_cooldown:
        return []

    users = db.query(SyntheticUser).all()
    nearby = find_nearby_users(sensor.latitude, sensor.longitude, users, radius_km=radius_km)
    if not nearby:
        return []

    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(seconds=cooldown_seconds)
    created: list[Notification] = []

    existing_for_inc = (
        db.query(Notification)
        .filter(Notification.incident_id == incident.id)
        .order_by(Notification.created_at.desc())
        .all()
    )
    latest_by_user: dict[str, Notification] = {}
    for n in existing_for_inc:
        if n.user_id not in latest_by_user:
            latest_by_user[n.user_id] = n

    for match in nearby:
        user: SyntheticUser = match["user"]
        dist_km: float = match["distance_km"]
        prev = latest_by_user.get(user.id)

        notif_type = "alert"
        if prev is not None and not force_bypass_cooldown:
            # Escalation check: severity increased from previous notification
            if incident.severity_level > prev.severity_level:
                notif_type = "escalation"
            else:
                # Deduplicate within cooldown or same-severity active incident
                prev_time = prev.created_at
                if prev_time.tzinfo is None:
                    prev_time = prev_time.replace(tzinfo=timezone.utc)
                if prev_time >= cutoff or prev.severity_level >= incident.severity_level:
                    continue

        msg = (
            f"[SIMULATED {incident.severity_label.upper()}] Possible hazard near {sensor.neighbourhood} "
            f"({dist_km:.2f} km from {sensor.name}): {triggering_parameter.upper()} at {triggering_value:.1f} µg/m³. "
            f"Demo notification only."
        )
        if notif_type == "escalation":
            msg = (
                f"[SIMULATED ESCALATION -> {incident.severity_label.upper()}] {sensor.name} "
                f"({dist_km:.2f} km away) escalated to {triggering_parameter.upper()} {triggering_value:.1f} µg/m³."
            )

        notif = Notification(
            id=f"NOTIF-{uuid.uuid4().hex[:10].upper()}",
            user_id=user.id,
            sensor_id=sensor.id,
            incident_id=incident.id,
            notification_type=notif_type,
            triggering_parameter=triggering_parameter,
            triggering_value=round(triggering_value, 2),
            severity_level=incident.severity_level,
            severity_label=incident.severity_label,
            distance_km=dist_km,
            neighbourhood=user.neighbourhood,
            message=msg,
            is_read=False,
            created_at=now,
        )
        db.add(notif)
        created.append(notif)

    if created:
        db.flush()
    return created


def dispatch_recovery_notifications(
    db: Session,
    incident: Incident,
    sensor: Optional[SyntheticSensor],
) -> list[Notification]:
    """Notify previously alerted synthetic users when an incident recovers."""
    prior_alerts = (
        db.query(Notification)
        .filter(
            Notification.incident_id == incident.id,
            Notification.notification_type.in_(["alert", "escalation"]),
        )
        .all()
    )
    if not prior_alerts:
        return []

    already_recovered = {
        n.user_id
        for n in db.query(Notification)
        .filter(
            Notification.incident_id == incident.id,
            Notification.notification_type == "recovery",
        )
        .all()
    }

    now = datetime.now(timezone.utc)
    seen_users: set[str] = set()
    created: list[Notification] = []

    for alert in prior_alerts:
        if alert.user_id in seen_users or alert.user_id in already_recovered:
            continue
        seen_users.add(alert.user_id)
        notif = Notification(
            id=f"NOTIF-{uuid.uuid4().hex[:10].upper()}",
            user_id=alert.user_id,
            sensor_id=alert.sensor_id,
            incident_id=incident.id,
            notification_type="recovery",
            triggering_parameter=alert.triggering_parameter,
            triggering_value=round(incident.pm25_peak or 20.0, 2),
            severity_level=1,
            severity_label="Normal",
            distance_km=alert.distance_km,
            neighbourhood=alert.neighbourhood,
            message=(
                f"[SIMULATED RECOVERY] Conditions near {sensor.neighbourhood if sensor else incident.neighbourhood} "
                f"have returned to simulated normal baseline for {incident.id}."
            ),
            is_read=False,
            created_at=now,
        )
        db.add(notif)
        created.append(notif)

    if created:
        db.flush()
    return created
