"""Isolation Forest air-quality anomaly detection operating on synthetic readings."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.db.models import Anomaly, EnvironmentalReading, SyntheticSensor
from app.ml.aq_anomaly_detection import MIN_HISTORICAL_SAMPLES, detect_air_quality_anomalies


def run_air_anomaly_detection(
    db: Session,
    contamination: float = 0.15,
    history_limit: int = 300,
) -> dict[str, Any]:
    """Run Person 2's Isolation Forest on synthetic EnvironmentalReading records."""
    sensors = {s.id: s for s in db.query(SyntheticSensor).all()}

    # Gather historical readings (excluding unavailable/missing)
    hist_rows = (
        db.query(EnvironmentalReading)
        .filter(EnvironmentalReading.pm25.isnot(None))
        .order_by(EnvironmentalReading.observation_time.desc())
        .limit(history_limit)
        .all()
    )

    if len(hist_rows) < MIN_HISTORICAL_SAMPLES:
        return {
            "status": "insufficient_data",
            "execution_mode": "insufficient_data",
            "training_sample_count": len(hist_rows),
            "min_required_samples": MIN_HISTORICAL_SAMPLES,
            "anomalies": [],
            "warning": f"Insufficient training samples ({len(hist_rows)} < {MIN_HISTORICAL_SAMPLES}).",
            "detected_at": datetime.now(timezone.utc).isoformat(),
        }

    # Latest reading per enabled sensor
    latest_by_sensor: dict[str, EnvironmentalReading] = {}
    for row in hist_rows:
        if row.sensor_id not in latest_by_sensor:
            latest_by_sensor[row.sensor_id] = row

    def _to_aq_records(rows: list[EnvironmentalReading]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for r in rows:
            s = sensors.get(r.sensor_id)
            lat = s.latitude if s else 24.0
            lon = s.longitude if s else 82.0
            if r.pm25 is not None:
                out.append(
                    {
                        "station_id": r.sensor_id,
                        "latitude": lat,
                        "longitude": lon,
                        "parameter": "pm25",
                        "value": r.pm25,
                        "unit": "µg/m³",
                        "observation_time": r.observation_time.isoformat(),
                    }
                )
            if r.pm10 is not None:
                out.append(
                    {
                        "station_id": r.sensor_id,
                        "latitude": lat,
                        "longitude": lon,
                        "parameter": "pm10",
                        "value": r.pm10,
                        "unit": "µg/m³",
                        "observation_time": r.observation_time.isoformat(),
                    }
                )
        return out

    hist_records = _to_aq_records(hist_rows)
    curr_records = _to_aq_records(list(latest_by_sensor.values()))

    ml_out = detect_air_quality_anomalies(
        historical_data=hist_records,
        current_data=curr_records,
        contamination=contamination,
        random_state=42,
    )

    anomalies_list = ml_out.get("anomalies", [])
    flagged = [a for a in anomalies_list if a.get("anomaly_label") == -1]

    return {
        "status": "success",
        "execution_mode": ml_out.get("summary", {}).get("execution_mode", "on_the_fly_model"),
        "training_sample_count": len(hist_records),
        "min_required_samples": MIN_HISTORICAL_SAMPLES,
        "evaluated_count": len(anomalies_list),
        "anomalous_count": len(flagged),
        "anomalies": anomalies_list,
        "flagged_anomalies": flagged,
        "summary": ml_out.get("summary", {}),
        "detected_at": datetime.now(timezone.utc).isoformat(),
    }
