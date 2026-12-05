"""Priority scoring & severity summary endpoints."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import settings
from app.db.database import get_db
from app.db.models import Incident
from app.services.priority_scoring import SEVERITY_LABELS, calculate_priority_score

router = APIRouter(prefix="/api/scoring", tags=["Scoring"])


class ScoringRequest(BaseModel):
    pm25: Optional[float] = None
    pm10: Optional[float] = None
    fire_hotspot_count: int = 0
    total_frp: float = 0.0
    nearest_user_km: Optional[float] = None
    affected_users_count: int = 0
    wind_alignment: str = "unknown"
    wind_speed_kmh: Optional[float] = None
    affected_sensors_count: int = 1
    persistence_ticks: int = 1
    trend_rising: bool = False


@router.get("/summary")
def scoring_summary(db: Session = Depends(get_db)):
    incidents = db.query(Incident).filter(Incident.status.in_(["active", "monitoring"])).all()
    by_level = {str(lvl): 0 for lvl in range(1, 5)}
    for inc in incidents:
        by_level[str(inc.severity_level)] = by_level.get(str(inc.severity_level), 0) + 1

    return {
        "disclosure": settings.DEMO_DISCLOSURE,
        "severity_scale": SEVERITY_LABELS,
        "thresholds": {
            "pm25_elevated": settings.PM25_ELEVATED,
            "pm25_high": settings.PM25_HIGH,
            "pm25_critical": settings.PM25_CRITICAL,
            "pm10_elevated": settings.PM10_ELEVATED,
            "pm10_high": settings.PM10_HIGH,
            "pm10_critical": settings.PM10_CRITICAL,
        },
        "weights": {
            "air_quality_intensity": 30,
            "fire_hotspot_density": 20,
            "residential_proximity": 20,
            "wind_alignment": 15,
            "persistence_and_trend": 15,
        },
        "active_by_level": by_level,
    }


@router.post("/calculate")
def calculate_score(body: ScoringRequest):
    return {
        "disclosure": settings.DEMO_DISCLOSURE,
        **calculate_priority_score(**body.model_dump()),
    }
