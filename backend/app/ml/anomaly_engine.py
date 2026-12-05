"""Unified ML Anomaly Engine orchestrating DBSCAN + Isolation Forest on SQLite."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.db.models import Anomaly, EnvironmentalReading, FireObservation, SyntheticSensor
from app.ml.air_anomaly import run_air_anomaly_detection
from app.ml.hotspot_clustering import run_hotspot_clustering


def run_ml_cycle(db: Session, persist_anomalies: bool = True) -> dict[str, Any]:
    """Run both DBSCAN fire clustering and Isolation Forest AQ anomaly detection."""
    hotspot_res = run_hotspot_clustering(db)
    aq_res = run_air_anomaly_detection(db)

    created_anomalies = 0
    if persist_anomalies and aq_res.get("flagged_anomalies"):
        sensors = {s.id: s for s in db.query(SyntheticSensor).all()}
        now = datetime.now(timezone.utc)
        for item in aq_res["flagged_anomalies"]:
            sid = item.get("station_id")
            if not sid or sid not in sensors:
                continue
            sensor = sensors[sid]
            param = item.get("parameter", "pm25")
            baseline = sensor.baseline_pm25 if param == "pm25" else sensor.baseline_pm10
            anom = Anomaly(
                id=f"ANOM-{uuid.uuid4().hex[:10].upper()}",
                sensor_id=sid,
                parameter=param,
                measured_value=float(item.get("measured_value", 0.0)),
                baseline_value=baseline,
                anomaly_score=float(item.get("anomaly_score", 0.0)),
                classification="anomalous",
                execution_mode=str(item.get("execution_mode", aq_res.get("execution_mode", "on_the_fly_model"))),
                feature_values={
                    "pm25_or_pm10": item.get("measured_value"),
                    "baseline_mean": baseline,
                    "latitude": item.get("latitude"),
                    "longitude": item.get("longitude"),
                },
                explanation=str(item.get("explanation", "Statistical deviation from station baseline.")),
                detected_at=now,
            )
            db.add(anom)
            created_anomalies += 1
        db.flush()

    return {
        "hotspots": hotspot_res,
        "air_anomalies": aq_res,
        "persisted_anomalies": created_anomalies,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def get_ml_status(db: Session) -> dict[str, Any]:
    """Return real ML model status, training sample counts, and persisted anomaly counts."""
    valid_readings = db.query(EnvironmentalReading).filter(EnvironmentalReading.pm25.isnot(None)).count()
    fire_obs_count = db.query(FireObservation).count()
    anomaly_count = db.query(Anomaly).count()
    insufficient = valid_readings < 5
    return {
        "status": "insufficient_data" if insufficient else "ready",
        "isolation_forest": {
            "algorithm": "IsolationForest (scikit-learn)",
            "training_sample_count": valid_readings * 2,  # pm25 + pm10 per reading
            "min_required_samples": 5,
            "insufficient_data": insufficient,
            "persisted_anomalies": anomaly_count,
        },
        "dbscan": {
            "algorithm": "DBSCAN (Haversine metric, scikit-learn)",
            "fire_observations_available": fire_obs_count,
            "eps_km": 3.0,
            "min_samples": 3,
        },
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }
