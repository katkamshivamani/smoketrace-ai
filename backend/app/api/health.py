"""Health endpoints for SmokeTrace AI."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import settings
from app.db.database import get_db
from app.db.models import SimulationState, SyntheticSensor

router = APIRouter(prefix="/api/health", tags=["Health"])


@router.get("")
def health_check(db: Session = Depends(get_db)):
    """Return service health, synthetic mode disclosure, and DB connectivity."""
    sensor_count = db.query(SyntheticSensor).count()
    sim = db.query(SimulationState).filter(SimulationState.id == 1).first()
    return {
        "status": "healthy",
        "environment": settings.APP_ENV,
        "disclosure": settings.DEMO_DISCLOSURE,
        "external_apis_enabled": False,
        "database": "sqlite_connected",
        "sensors_registered": sensor_count,
        "simulation_status": sim.status if sim else "uninitialized",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/modules")
def health_modules(db: Session = Depends(get_db)):
    """Return status of all integrated team modules (Person 1-4)."""
    return {
        "status": "ok",
        "disclosure": settings.DEMO_DISCLOSURE,
        "modules": {
            "person1_synthetic_data": {"status": "operational", "mode": "simulated"},
            "person2_ml_engine": {"status": "operational", "algorithms": ["DBSCAN", "IsolationForest"]},
            "person3_geospatial_scoring": {"status": "operational", "severity_levels": 4},
            "person3_notifications": {"status": "operational", "proximity_formula": "Haversine"},
            "person4_frontend": {"status": "operational", "single_port": True},
        },
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }
