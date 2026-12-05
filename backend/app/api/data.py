"""Synthetic environmental data & sensor management endpoints."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import settings
from app.db.database import get_db
from app.db.models import (
    Anomaly,
    EnvironmentalReading,
    FireObservation,
    Incident,
    Notification,
    SimulationState,
    SyntheticSensor,
)
from app.services.mock_environment import get_fictional_geography
from app.services.sensor_service import create_sensor, list_sensors_with_latest, set_sensor_status

router = APIRouter(prefix="/api/data", tags=["Synthetic Data"])
sensors_router = APIRouter(prefix="/api/sensors", tags=["Sensor Management"])


class SensorCreateRequest(BaseModel):
    name: str
    district_id: str
    neighbourhood: str
    latitude: float
    longitude: float
    sensor_type: str = "air_quality"


class SensorStatusRequest(BaseModel):
    operational_status: Optional[str] = None
    data_quality_status: Optional[str] = None
    is_enabled: Optional[bool] = None
    name: Optional[str] = None


@router.get("/overview")
def data_overview(db: Session = Depends(get_db)):
    sensors = db.query(SyntheticSensor).all()
    reporting = [s for s in sensors if s.is_enabled and s.operational_status == "active"]
    active_incs = db.query(Incident).filter(Incident.status.in_(["active", "monitoring"])).all()
    severe_incs = [i for i in active_incs if i.severity_level >= 3]
    anomalies_count = db.query(Anomaly).count()
    fires_count = db.query(FireObservation).count()
    unread_notifs = db.query(Notification).filter(Notification.is_read == False).count()  # noqa: E712
    sim = db.query(SimulationState).filter(SimulationState.id == 1).first()

    # Average PM2.5 and PM10 from latest reading per reporting sensor
    pm25_vals: list[float] = []
    pm10_vals: list[float] = []
    for s in reporting:
        rd = (
            db.query(EnvironmentalReading)
            .filter(EnvironmentalReading.sensor_id == s.id)
            .order_by(EnvironmentalReading.observation_time.desc())
            .first()
        )
        if rd and rd.pm25 is not None:
            pm25_vals.append(rd.pm25)
        if rd and rd.pm10 is not None:
            pm10_vals.append(rd.pm10)

    avg_pm25 = round(sum(pm25_vals) / len(pm25_vals), 2) if pm25_vals else None
    avg_pm10 = round(sum(pm10_vals) / len(pm10_vals), 2) if pm10_vals else None

    overall_status = "Normal"
    if any(i.severity_level == 4 for i in active_incs):
        overall_status = "Critical"
    elif any(i.severity_level == 3 for i in active_incs):
        overall_status = "High"
    elif any(i.severity_level == 2 for i in active_incs):
        overall_status = "Elevated"

    return {
        "disclosure": settings.DEMO_DISCLOSURE,
        "overall_status": overall_status,
        "active_incidents": len(active_incs),
        "severe_incidents": len(severe_incs),
        "total_sensors": len(sensors),
        "sensors_reporting": len(reporting),
        "anomaly_count": anomalies_count,
        "fire_hotspot_count": fires_count,
        "avg_pm25": avg_pm25,
        "avg_pm10": avg_pm10,
        "unread_notifications": unread_notifs,
        "data_quality_status": "simulated",
        "simulation": {
            "status": sim.status if sim else "paused",
            "scenario": sim.scenario if sim else "normal",
            "tick_count": sim.tick_count if sim else 0,
            "simulated_time": sim.simulated_time.isoformat() if sim and sim.simulated_time else None,
            "last_tick_at": sim.last_tick_at.isoformat() if sim and sim.last_tick_at else None,
        },
    }


@router.get("/readings")
def get_readings(
    sensor_id: Optional[str] = None,
    district_id: Optional[str] = None,
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    q = db.query(EnvironmentalReading)
    if sensor_id:
        q = q.filter(EnvironmentalReading.sensor_id == sensor_id)
    if district_id:
        q = q.filter(EnvironmentalReading.district_id == district_id)
    rows = q.order_by(EnvironmentalReading.observation_time.desc()).limit(limit).all()
    return {
        "disclosure": settings.DEMO_DISCLOSURE,
        "count": len(rows),
        "readings": [
            {
                "id": r.id,
                "sensor_id": r.sensor_id,
                "district_id": r.district_id,
                "timestamp": r.timestamp.isoformat(),
                "observation_time": r.observation_time.isoformat(),
                "generated_time": r.generated_time.isoformat(),
                "pm25": r.pm25,
                "pm10": r.pm10,
                "aqi": r.aqi,
                "temperature": r.temperature,
                "humidity": r.humidity,
                "wind_speed": r.wind_speed,
                "wind_direction": r.wind_direction,
                "data_quality_status": r.data_quality_status,
            }
            for r in rows
        ],
    }


@router.get("/sensors")
def get_data_sensors(db: Session = Depends(get_db)):
    sensors = list_sensors_with_latest(db)
    return {
        "disclosure": settings.DEMO_DISCLOSURE,
        "count": len(sensors),
        "sensors": sensors,
    }


@router.get("/fire-observations")
def get_fire_observations(
    district_id: Optional[str] = None,
    confidence: Optional[str] = None,
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    q = db.query(FireObservation)
    if district_id:
        q = q.filter(FireObservation.district_id == district_id)
    if confidence:
        q = q.filter(FireObservation.confidence == confidence)
    rows = q.order_by(FireObservation.observation_time.desc()).limit(limit).all()
    return {
        "disclosure": settings.DEMO_DISCLOSURE,
        "count": len(rows),
        "observations": [
            {
                "id": f.id,
                "district_id": f.district_id,
                "district_name": f.district_name,
                "latitude": f.latitude,
                "longitude": f.longitude,
                "frp": f.frp,
                "confidence": f.confidence,
                "cluster_id": f.cluster_id,
                "observation_time": f.observation_time.isoformat(),
                "generated_time": f.generated_time.isoformat(),
                "data_quality_status": f.data_quality_status,
            }
            for f in rows
        ],
    }


@router.get("/environment")
def get_environment():
    return {
        "disclosure": settings.DEMO_DISCLOSURE,
        "geography": get_fictional_geography(),
    }


# Sensor management routes
@sensors_router.get("")
def list_sensors(db: Session = Depends(get_db)):
    return {"disclosure": settings.DEMO_DISCLOSURE, "sensors": list_sensors_with_latest(db)}


@sensors_router.post("")
def add_sensor(body: SensorCreateRequest, db: Session = Depends(get_db)):
    sensor = create_sensor(
        db=db,
        name=body.name,
        district_id=body.district_id,
        neighbourhood=body.neighbourhood,
        latitude=body.latitude,
        longitude=body.longitude,
        sensor_type=body.sensor_type,
    )
    return {"status": "created", "sensor_id": sensor.id, "name": sensor.name}


@sensors_router.patch("/{sensor_id}")
def update_sensor(sensor_id: str, body: SensorStatusRequest, db: Session = Depends(get_db)):
    updated = set_sensor_status(
        db=db,
        sensor_id=sensor_id,
        operational_status=body.operational_status,
        data_quality_status=body.data_quality_status,
        is_enabled=body.is_enabled,
        name=body.name,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Synthetic sensor not found")
    return {
        "id": updated.id,
        "name": updated.name,
        "operational_status": updated.operational_status,
        "data_quality_status": updated.data_quality_status,
        "is_enabled": updated.is_enabled,
    }


@sensors_router.get("/{sensor_id}/history")
def get_sensor_history(sensor_id: str, limit: int = 40, db: Session = Depends(get_db)):
    sensor = db.query(SyntheticSensor).filter(SyntheticSensor.id == sensor_id).first()
    if not sensor:
        raise HTTPException(status_code=404, detail="Synthetic sensor not found")
    rows = (
        db.query(EnvironmentalReading)
        .filter(EnvironmentalReading.sensor_id == sensor_id)
        .order_by(EnvironmentalReading.observation_time.desc())
        .limit(limit)
        .all()
    )
    return {
        "sensor_id": sensor.id,
        "name": sensor.name,
        "operational_status": sensor.operational_status,
        "data_quality_status": sensor.data_quality_status,
        "history": [
            {
                "observation_time": r.observation_time.isoformat(),
                "pm25": r.pm25,
                "pm10": r.pm10,
                "aqi": r.aqi,
                "data_quality_status": r.data_quality_status,
            }
            for r in reversed(rows)
        ],
    }
