"""Synthetic sensor management service (CRUD, failure & delayed simulation)."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.db.models import EnvironmentalReading, SyntheticSensor
from app.services.mock_environment import DISTRICT_BY_ID


def list_sensors_with_latest(db: Session) -> list[dict[str, Any]]:
    """Return all synthetic sensors enriched with latest reading and reading count."""
    sensors = db.query(SyntheticSensor).order_by(SyntheticSensor.id).all()
    results: list[dict[str, Any]] = []
    for s in sensors:
        latest = (
            db.query(EnvironmentalReading)
            .filter(EnvironmentalReading.sensor_id == s.id)
            .order_by(EnvironmentalReading.observation_time.desc())
            .first()
        )
        total_readings = db.query(EnvironmentalReading).filter(EnvironmentalReading.sensor_id == s.id).count()
        results.append(
            {
                "id": s.id,
                "name": s.name,
                "district_id": s.district_id,
                "district_name": s.district_name,
                "neighbourhood": s.neighbourhood,
                "latitude": s.latitude,
                "longitude": s.longitude,
                "sensor_type": s.sensor_type,
                "operational_status": s.operational_status,
                "data_quality_status": s.data_quality_status,
                "is_enabled": s.is_enabled,
                "baseline_pm25": s.baseline_pm25,
                "baseline_pm10": s.baseline_pm10,
                "last_reading_at": s.last_reading_at.isoformat() if s.last_reading_at else None,
                "historical_reading_count": total_readings,
                "latest_reading": (
                    {
                        "id": latest.id,
                        "pm25": latest.pm25,
                        "pm10": latest.pm10,
                        "aqi": latest.aqi,
                        "temperature": latest.temperature,
                        "humidity": latest.humidity,
                        "wind_speed": latest.wind_speed,
                        "wind_direction": latest.wind_direction,
                        "data_quality_status": latest.data_quality_status,
                        "observation_time": latest.observation_time.isoformat(),
                    }
                    if latest
                    else None
                ),
            }
        )
    return results


def create_sensor(
    db: Session,
    name: str,
    district_id: str,
    neighbourhood: str,
    latitude: float,
    longitude: float,
    sensor_type: str = "air_quality",
) -> SyntheticSensor:
    """Create a new fictional sensor station."""
    district = DISTRICT_BY_ID.get(district_id)
    district_name = district.name if district else district_id.replace("-", " ").title()
    sensor = SyntheticSensor(
        id=f"SEN-CUSTOM-{uuid.uuid4().hex[:6].upper()}",
        name=name,
        district_id=district_id,
        district_name=district_name,
        neighbourhood=neighbourhood,
        latitude=latitude,
        longitude=longitude,
        sensor_type=sensor_type,
        operational_status="active",
        data_quality_status="simulated",
        baseline_pm25=district.base_pm25 if district else 20.0,
        baseline_pm10=district.base_pm10 if district else 40.0,
        is_enabled=True,
        last_reading_at=datetime.now(timezone.utc),
    )
    db.add(sensor)
    db.commit()
    db.refresh(sensor)
    return sensor


def set_sensor_status(
    db: Session,
    sensor_id: str,
    operational_status: Optional[str] = None,
    data_quality_status: Optional[str] = None,
    is_enabled: Optional[bool] = None,
    name: Optional[str] = None,
) -> Optional[SyntheticSensor]:
    """Update sensor operational state (active, malfunction, delayed, disabled)."""
    sensor = db.query(SyntheticSensor).filter(SyntheticSensor.id == sensor_id).first()
    if not sensor:
        return None
    if name is not None:
        sensor.name = name
    if is_enabled is not None:
        sensor.is_enabled = is_enabled
        if not is_enabled:
            sensor.operational_status = "disabled"
            sensor.data_quality_status = "unavailable"
        elif operational_status is None:
            sensor.operational_status = "active"
            sensor.data_quality_status = "simulated"
    if operational_status is not None:
        sensor.operational_status = operational_status
        if operational_status == "malfunction":
            sensor.data_quality_status = "unavailable"
        elif operational_status == "delayed":
            sensor.data_quality_status = "delayed"
        elif operational_status == "active":
            sensor.is_enabled = True
            sensor.data_quality_status = "simulated"
    if data_quality_status is not None:
        sensor.data_quality_status = data_quality_status
    db.commit()
    db.refresh(sensor)
    return sensor
