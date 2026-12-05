"""Historical Editions & Archive endpoints (Sentinel-inspired immutable situation reports)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config import settings
from app.db.database import get_db
from app.db.models import EditionSnapshot, HistoricalEdition, Incident

router = APIRouter(tags=["Editions & Archive"])


def _serialize_edition(ed: HistoricalEdition, include_snapshots: bool = True) -> dict:
    data = {
        "id": ed.id,
        "edition_number": ed.edition_number,
        "headline": ed.headline,
        "summary": ed.summary,
        "max_severity_level": ed.max_severity_level,
        "is_quiet_day": ed.is_quiet_day,
        "scenario": ed.scenario,
        "tick_number": ed.tick_number,
        "active_incidents_count": ed.active_incidents_count,
        "sensors_reporting": ed.sensors_reporting,
        "sensors_total": ed.sensors_total,
        "avg_pm25": ed.avg_pm25,
        "avg_pm10": ed.avg_pm10,
        "watchlist": ed.watchlist or [],
        "diff_summary": ed.diff_summary or {},
        "severity_config": ed.severity_config or {},
        "notes": ed.notes,
        "published_at": ed.published_at.isoformat(),
        "disclosure": settings.DEMO_DISCLOSURE,
    }
    if include_snapshots:
        data["snapshots"] = [
            {
                "id": s.id,
                "incident_id": s.incident_id,
                "title": s.title,
                "category": s.category,
                "district_name": s.district_name,
                "neighbourhood": s.neighbourhood,
                "latitude": s.latitude,
                "longitude": s.longitude,
                "severity_level": s.severity_level,
                "severity_label": s.severity_label,
                "priority_score": s.priority_score,
                "status": s.status,
                "explanation": s.explanation,
                "figures": s.figures or {},
            }
            for s in sorted(ed.snapshots, key=lambda x: (x.severity_level, x.priority_score), reverse=True)
        ]
    return data


@router.get("/api/editions")
def list_editions(limit: int = Query(default=30, ge=1, le=100), db: Session = Depends(get_db)):
    rows = (
        db.query(HistoricalEdition)
        .order_by(HistoricalEdition.edition_number.desc())
        .limit(limit)
        .all()
    )
    return {
        "disclosure": settings.DEMO_DISCLOSURE,
        "count": len(rows),
        "editions": [_serialize_edition(ed, include_snapshots=False) for ed in rows],
    }


@router.get("/api/editions/latest")
def get_latest_edition(db: Session = Depends(get_db)):
    ed = (
        db.query(HistoricalEdition)
        .order_by(HistoricalEdition.edition_number.desc())
        .first()
    )
    if not ed:
        raise HTTPException(status_code=404, detail="No editions published yet")
    return _serialize_edition(ed, include_snapshots=True)


@router.get("/api/editions/{edition_id}")
def get_edition_by_id(edition_id: int, db: Session = Depends(get_db)):
    ed = (
        db.query(HistoricalEdition)
        .filter(
            (HistoricalEdition.edition_number == edition_id) | (HistoricalEdition.id == edition_id)
        )
        .first()
    )
    if not ed:
        raise HTTPException(status_code=404, detail="Historical edition not found")
    return _serialize_edition(ed, include_snapshots=True)


@router.get("/api/archive")
def get_archive(
    severity_level: int | None = Query(default=None, ge=1, le=4),
    category: str | None = None,
    status: str | None = None,
    limit: int = Query(default=100, ge=1, le=300),
    db: Session = Depends(get_db),
):
    q = db.query(Incident)
    if severity_level is not None:
        q = q.filter(Incident.severity_level == severity_level)
    if category:
        q = q.filter(Incident.category == category)
    if status:
        q = q.filter(Incident.status == status)
    incidents = q.order_by(Incident.detected_at.desc()).limit(limit).all()
    editions = db.query(HistoricalEdition).order_by(HistoricalEdition.edition_number.desc()).limit(30).all()

    return {
        "disclosure": settings.DEMO_DISCLOSURE,
        "incidents": [
            {
                "id": i.id,
                "title": i.title,
                "category": i.category,
                "district_name": i.district_name,
                "neighbourhood": i.neighbourhood,
                "severity_level": i.severity_level,
                "severity_label": i.severity_label,
                "priority_score": i.priority_score,
                "status": i.status,
                "recovery_status": i.recovery_status,
                "detected_at": i.detected_at.isoformat(),
                "resolved_at": i.resolved_at.isoformat() if i.resolved_at else None,
            }
            for i in incidents
        ],
        "editions": [_serialize_edition(e, include_snapshots=False) for e in editions],
    }


@router.get("/api/archive/summary")
def get_archive_summary(db: Session = Depends(get_db)):
    total_incidents = db.query(Incident).count()
    resolved_incidents = db.query(Incident).filter(Incident.status == "resolved").count()
    total_editions = db.query(HistoricalEdition).count()
    latest_l3 = (
        db.query(Incident)
        .filter(Incident.severity_level >= 3)
        .order_by(Incident.detected_at.desc())
        .first()
    )
    return {
        "disclosure": settings.DEMO_DISCLOSURE,
        "total_incidents": total_incidents,
        "resolved_incidents": resolved_incidents,
        "active_incidents": total_incidents - resolved_incidents,
        "total_editions": total_editions,
        "latest_high_severity_incident": latest_l3.id if latest_l3 else None,
        "latest_high_severity_at": latest_l3.detected_at.isoformat() if latest_l3 else None,
    }
