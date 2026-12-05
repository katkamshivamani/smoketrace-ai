"""Machine learning endpoints (DBSCAN hotspots & Isolation Forest anomalies)."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import settings
from app.db.database import get_db
from app.db.models import Anomaly
from app.ml.air_anomaly import run_air_anomaly_detection
from app.ml.anomaly_engine import get_ml_status, run_ml_cycle
from app.ml.fire_analysis import analyze_fire_hotspots

router = APIRouter(prefix="/api/ml", tags=["Machine Learning"])


class ClusterRequest(BaseModel):
    eps_km: float = Field(default=3.0, ge=0.5, le=25.0)
    min_samples: int = Field(default=3, ge=2, le=20)


class AnomalyDetectRequest(BaseModel):
    contamination: float = Field(default=0.15, ge=0.01, le=0.5)
    persist: bool = True


@router.get("/hotspots")
def get_hotspots(
    eps_km: float = Query(default=3.0, ge=0.5, le=25.0),
    min_samples: int = Query(default=3, ge=2, le=20),
    db: Session = Depends(get_db),
):
    res = analyze_fire_hotspots(db, eps_km=eps_km, min_samples=min_samples)
    db.commit()
    return {"disclosure": settings.DEMO_DISCLOSURE, **res}


@router.post("/hotspots/cluster")
def trigger_hotspot_clustering(body: ClusterRequest, db: Session = Depends(get_db)):
    res = analyze_fire_hotspots(db, eps_km=body.eps_km, min_samples=body.min_samples)
    db.commit()
    return {"disclosure": settings.DEMO_DISCLOSURE, **res}


@router.get("/anomalies")
def get_anomalies(
    limit: int = Query(default=50, ge=1, le=200),
    sensor_id: Optional[str] = None,
    db: Session = Depends(get_db),
):
    q = db.query(Anomaly)
    if sensor_id:
        q = q.filter(Anomaly.sensor_id == sensor_id)
    rows = q.order_by(Anomaly.detected_at.desc()).limit(limit).all()
    return {
        "disclosure": settings.DEMO_DISCLOSURE,
        "count": len(rows),
        "anomalies": [
            {
                "id": a.id,
                "sensor_id": a.sensor_id,
                "incident_id": a.incident_id,
                "parameter": a.parameter,
                "measured_value": a.measured_value,
                "baseline_value": a.baseline_value,
                "anomaly_score": a.anomaly_score,
                "classification": a.classification,
                "execution_mode": a.execution_mode,
                "feature_values": a.feature_values,
                "explanation": a.explanation,
                "detected_at": a.detected_at.isoformat(),
            }
            for a in rows
        ],
    }


@router.post("/anomalies/detect")
def trigger_anomaly_detection(body: AnomalyDetectRequest, db: Session = Depends(get_db)):
    if body.persist:
        res = run_ml_cycle(db, persist_anomalies=True)
        db.commit()
        return {"disclosure": settings.DEMO_DISCLOSURE, **res["air_anomalies"], "persisted": res["persisted_anomalies"]}
    res = run_air_anomaly_detection(db, contamination=body.contamination)
    return {"disclosure": settings.DEMO_DISCLOSURE, **res}


@router.get("/status")
def ml_status(db: Session = Depends(get_db)):
    return {"disclosure": settings.DEMO_DISCLOSURE, **get_ml_status(db)}
