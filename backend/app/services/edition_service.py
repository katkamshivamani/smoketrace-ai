"""Sentinel-inspired immutable Historical Edition & Archive service."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.config import settings
from app.db.models import (
    EditionSnapshot,
    EnvironmentalReading,
    HistoricalEdition,
    Incident,
    SimulationState,
    SyntheticSensor,
)


def publish_edition(db: Session, sim_state: SimulationState, reason: str = "scheduled_tick") -> HistoricalEdition:
    """Create an immutable HistoricalEdition and snapshot all open/monitoring incidents."""
    last_ed = (
        db.query(HistoricalEdition)
        .order_by(HistoricalEdition.edition_number.desc())
        .first()
    )
    next_num = (last_ed.edition_number + 1) if last_ed else 1

    open_incidents = (
        db.query(Incident)
        .filter(Incident.status.in_(["active", "monitoring"]))
        .order_by(Incident.severity_level.desc(), Incident.priority_score.desc())
        .all()
    )

    sensors = db.query(SyntheticSensor).all()
    reporting_sensors = [s for s in sensors if s.is_enabled and s.operational_status == "active"]

    # Latest reading averages
    latest_pm25: list[float] = []
    latest_pm10: list[float] = []
    watchlist: list[dict[str, Any]] = []

    for s in reporting_sensors:
        rd = (
            db.query(EnvironmentalReading)
            .filter(EnvironmentalReading.sensor_id == s.id)
            .order_by(EnvironmentalReading.observation_time.desc())
            .first()
        )
        if rd and rd.pm25 is not None:
            latest_pm25.append(rd.pm25)
            if 28.0 <= rd.pm25 < settings.PM25_ELEVATED:
                watchlist.append(
                    {
                        "sensor_id": s.id,
                        "district": s.district_name,
                        "metric": "PM2.5",
                        "value": round(rd.pm25, 1),
                        "threshold": settings.PM25_ELEVATED,
                        "note": f"Within 20% of Elevated threshold ({rd.pm25:.1f}/{settings.PM25_ELEVATED} µg/m³)",
                    }
                )
        if rd and rd.pm10 is not None:
            latest_pm10.append(rd.pm10)

    avg_pm25 = round(sum(latest_pm25) / len(latest_pm25), 2) if latest_pm25 else None
    avg_pm10 = round(sum(latest_pm10) / len(latest_pm10), 2) if latest_pm10 else None

    max_sev = max((i.severity_level for i in open_incidents), default=1)
    is_quiet = max_sev <= 1 or len(open_incidents) == 0

    if is_quiet:
        headline = f"Edition #{next_num}: Nova City Synthetic All-Clear"
        summary = (
            f"All {len(reporting_sensors)}/{len(sensors)} reporting synthetic stations are within "
            f"normal simulated thresholds under scenario '{sim_state.scenario}'."
        )
    else:
        top = open_incidents[0]
        headline = f"Edition #{next_num}: {top.severity_label} Simulated Hazard in {top.district_name}"
        summary = (
            f"{len(open_incidents)} active/monitoring simulated incident(s) tracked. "
            f"Lead event: {top.title} (Priority {top.priority_score:.1f}/100)."
        )

    prev_ids = {snap.incident_id for snap in last_ed.snapshots} if last_ed else set()
    curr_ids = {i.id for i in open_incidents}
    diff_summary = {
        "new": len(curr_ids - prev_ids),
        "persisting": len(curr_ids & prev_ids),
        "resolved_since_last": len(prev_ids - curr_ids),
        "trigger": reason,
    }

    edition = HistoricalEdition(
        edition_number=next_num,
        headline=headline,
        summary=summary,
        max_severity_level=max_sev,
        is_quiet_day=is_quiet,
        scenario=sim_state.scenario,
        tick_number=sim_state.tick_count,
        active_incidents_count=len(open_incidents),
        sensors_reporting=len(reporting_sensors),
        sensors_total=len(sensors),
        avg_pm25=avg_pm25,
        avg_pm10=avg_pm10,
        watchlist=watchlist[:8],
        diff_summary=diff_summary,
        severity_config={
            "pm25_elevated": settings.PM25_ELEVATED,
            "pm25_high": settings.PM25_HIGH,
            "pm25_critical": settings.PM25_CRITICAL,
        },
        notes=f"{settings.DEMO_DISCLOSURE}. Edition published at tick {sim_state.tick_count}.",
        published_at=sim_state.simulated_time or datetime.now(timezone.utc),
    )
    db.add(edition)
    db.flush()

    for inc in open_incidents:
        db.add(
            EditionSnapshot(
                edition_id=edition.id,
                incident_id=inc.id,
                title=inc.title,
                category=inc.category,
                district_name=inc.district_name,
                neighbourhood=inc.neighbourhood,
                latitude=inc.latitude,
                longitude=inc.longitude,
                severity_level=inc.severity_level,
                severity_label=inc.severity_label,
                priority_score=inc.priority_score,
                status=inc.status,
                explanation=inc.explanation,
                figures={
                    "pm25_peak": inc.pm25_peak,
                    "pm10_peak": inc.pm10_peak,
                    "affected_users_count": inc.affected_users_count,
                },
            )
        )
    db.flush()
    return edition
