"""Synthetic geospatial map endpoints (100% offline, fictional Nova City)."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import settings
from app.db.database import get_db
from app.db.models import FireObservation, Incident, SimulationState, SyntheticUser
from app.services.mock_environment import get_fictional_geography
from app.services.sensor_service import list_sensors_with_latest

router = APIRouter(prefix="/api/map", tags=["Geospatial Map"])


@router.get("/overview")
def map_overview(db: Session = Depends(get_db)):
    geo = get_fictional_geography()
    sensors = list_sensors_with_latest(db)
    incidents = db.query(Incident).filter(Incident.status.in_(["active", "monitoring"])).all()
    fires = db.query(FireObservation).order_by(FireObservation.observation_time.desc()).limit(60).all()
    sim = db.query(SimulationState).filter(SimulationState.id == 1).first()
    radius_km = sim.alert_radius_km if sim else settings.DEFAULT_ALERT_RADIUS_KM

    return {
        "disclosure": settings.DEMO_DISCLOSURE,
        "geography": geo,
        "sensors": sensors,
        "incidents": [
            {
                "id": i.id,
                "title": i.title,
                "category": i.category,
                "district_name": i.district_name,
                "neighbourhood": i.neighbourhood,
                "latitude": i.latitude,
                "longitude": i.longitude,
                "severity_level": i.severity_level,
                "severity_label": i.severity_label,
                "priority_score": i.priority_score,
                "status": i.status,
                "affected_users_count": i.affected_users_count,
            }
            for i in incidents
        ],
        "fire_observations": [
            {
                "id": f.id,
                "district_name": f.district_name,
                "latitude": f.latitude,
                "longitude": f.longitude,
                "frp": f.frp,
                "confidence": f.confidence,
                "cluster_id": f.cluster_id,
                "observation_time": f.observation_time.isoformat(),
            }
            for f in fires
        ],
        "alert_radius_km": radius_km,
    }


@router.get("/sensors")
def map_sensors(db: Session = Depends(get_db)):
    return {"disclosure": settings.DEMO_DISCLOSURE, "sensors": list_sensors_with_latest(db)}


@router.get("/incidents")
def map_incidents(db: Session = Depends(get_db)):
    incidents = db.query(Incident).filter(Incident.status.in_(["active", "monitoring"])).all()
    return {
        "disclosure": settings.DEMO_DISCLOSURE,
        "incidents": [
            {
                "id": i.id,
                "title": i.title,
                "category": i.category,
                "latitude": i.latitude,
                "longitude": i.longitude,
                "severity_level": i.severity_level,
                "severity_label": i.severity_label,
                "priority_score": i.priority_score,
                "status": i.status,
            }
            for i in incidents
        ],
    }


@router.get("/users")
def map_users(db: Session = Depends(get_db)):
    users = db.query(SyntheticUser).all()
    return {
        "disclosure": settings.DEMO_DISCLOSURE,
        "count": len(users),
        "users": [
            {
                "id": u.id,
                "display_name": u.display_name,
                "district_id": u.district_id,
                "neighbourhood": u.neighbourhood,
                "latitude": u.latitude,
                "longitude": u.longitude,
                "alert_radius_km": u.alert_radius_km,
            }
            for u in users
        ],
    }


@router.get("/coverage")
def map_coverage(db: Session = Depends(get_db)):
    incidents = db.query(Incident).filter(Incident.status == "active").all()
    sim = db.query(SimulationState).filter(SimulationState.id == 1).first()
    radius_km = sim.alert_radius_km if sim else settings.DEFAULT_ALERT_RADIUS_KM
    return {
        "disclosure": settings.DEMO_DISCLOSURE,
        "alert_radius_km": radius_km,
        "circles": [
            {
                "incident_id": i.id,
                "latitude": i.latitude,
                "longitude": i.longitude,
                "radius_km": radius_km,
                "severity_level": i.severity_level,
            }
            for i in incidents
        ],
    }
