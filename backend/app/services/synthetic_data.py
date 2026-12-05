"""Deterministic synthetic data generator for SmokeTrace AI.

Generates reproducible fictional sensors, residential users, 30-day historical
readings, fire observations, incidents, and initial historical editions.
"""
from __future__ import annotations

import random
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.config import settings
from app.db.models import (
    Anomaly,
    EditionSnapshot,
    EnvironmentalReading,
    FireObservation,
    HistoricalEdition,
    Incident,
    Notification,
    SimulationScenario,
    SimulationState,
    SyntheticSensor,
    SyntheticUser,
    UserReadStatus,
)
from app.services.mock_environment import DISTRICTS, DISTRICT_BY_ID, SCENARIOS


FIRST_NAMES = [
    "Aarav", "Elena", "Marcus", "Priya", "Liam", "Nadia", "Kiran", "Sofia",
    "Devon", "Meera", "Julian", "Tara", "Rohan", "Clara", "Soren", "Ananya",
]
LAST_NAMES = [
    "Vance", "Patel", "Mercer", "Kulkarni", "Lindqvist", "Rao", "Chen", "Morales",
    "Sinha", "Bauer", "Nair", "Kowalski", "Iyer", "Bennett", "Das", "okafor",
]
VULNERABILITY_GROUPS = ["general", "general", "general", "elderly", "respiratory_sensitive", "pediatric"]


def compute_synthetic_aqi(pm25: Optional[float], pm10: Optional[float]) -> Optional[int]:
    """Compute a synthetic AQI value (0-500) from PM2.5 and PM10 without fake zeroes."""
    if pm25 is None and pm10 is None:
        return None
    sub_25 = 0.0
    if pm25 is not None:
        if pm25 <= 12:
            sub_25 = (pm25 / 12.0) * 50.0
        elif pm25 <= 35.4:
            sub_25 = 50.0 + ((pm25 - 12.0) / 23.4) * 50.0
        elif pm25 <= 55.4:
            sub_25 = 100.0 + ((pm25 - 35.4) / 20.0) * 50.0
        elif pm25 <= 150.4:
            sub_25 = 150.0 + ((pm25 - 55.4) / 95.0) * 100.0
        else:
            sub_25 = min(500.0, 250.0 + ((pm25 - 150.4) / 150.0) * 200.0)
    sub_10 = 0.0
    if pm10 is not None:
        sub_10 = min(500.0, (pm10 / 250.0) * 200.0)
    return int(round(max(sub_25, sub_10)))


def severity_from_score(score: float) -> tuple[int, str]:
    """Map 0-100 priority score to Sentinel 4-level severity."""
    if score >= 75.0:
        return 4, "Critical"
    if score >= 52.0:
        return 3, "High"
    if score >= 28.0:
        return 2, "Elevated"
    return 1, "Normal"


def _make_id(prefix: str, rng: random.Random) -> str:
    return f"{prefix}-{rng.randint(100000, 999999)}"


def seed_synthetic_database(db: Session, seed: int = 42, force_reset: bool = False) -> dict[str, int]:
    """Populate SQLite with deterministic synthetic baseline data.

    Guarantees at least:
    - 32 synthetic sensors (>= 30)
    - 160 synthetic residential users (>= 150)
    - 30 days of historical readings (120+ historical records, 160+ AQ observations)
    - 60 fictional fire observations (>= 50)
    - 24 fictional incidents (>= 20)
    - 10 historical editions
    """
    existing_sensors = db.query(SyntheticSensor).count()
    if existing_sensors > 0 and not force_reset:
        return {
            "sensors": existing_sensors,
            "users": db.query(SyntheticUser).count(),
            "readings": db.query(EnvironmentalReading).count(),
            "fires": db.query(FireObservation).count(),
            "incidents": db.query(Incident).count(),
            "editions": db.query(HistoricalEdition).count(),
        }

    if force_reset:
        db.query(UserReadStatus).delete()
        db.query(Notification).delete()
        db.query(Anomaly).delete()
        db.query(EditionSnapshot).delete()
        db.query(HistoricalEdition).delete()
        db.query(Incident).delete()
        db.query(FireObservation).delete()
        db.query(EnvironmentalReading).delete()
        db.query(SyntheticUser).delete()
        db.query(SyntheticSensor).delete()
        db.query(SimulationScenario).delete()
        db.query(SimulationState).delete()
        db.flush()

    rng = random.Random(seed)
    now = datetime.now(timezone.utc).replace(microsecond=0)

    # 1. Seed Scenarios
    for sc in SCENARIOS.values():
        db.add(
            SimulationScenario(
                id=sc["id"],
                name=sc["name"],
                description=sc["description"],
                default_intensity=sc["default_intensity"],
                config_json={"intensity": sc["default_intensity"]},
            )
        )

    # 2. Seed SimulationState singleton
    sim_state = SimulationState(
        id=1,
        status="paused",
        scenario=settings.DEFAULT_SCENARIO,
        seed=seed,
        intensity=settings.DEFAULT_INTENSITY,
        speed_multiplier=1.0,
        tick_interval_seconds=settings.DEFAULT_TICK_INTERVAL_SECONDS,
        tick_count=0,
        simulated_time=now,
        last_tick_at=now,
        alert_radius_km=settings.DEFAULT_ALERT_RADIUS_KM,
        ml_status="ready",
    )
    db.add(sim_state)

    # 3. Seed 32 Synthetic Sensors (4 per district, spread across each region)
    sensors: list[SyntheticSensor] = []
    for d_idx, district in enumerate(DISTRICTS):
        for s_idx in range(4):
            neighbourhood = district.neighbourhoods[s_idx % len(district.neighbourhoods)]
            lat = round(district.center_lat + rng.uniform(-0.32, 0.32), 5)
            lon = round(district.center_lon + rng.uniform(-0.35, 0.35), 5)
            sensor_id = f"SEN-{district.id[:4].upper()}-{d_idx * 4 + s_idx + 1:02d}"
            sensor_type = "multi_hazard" if s_idx == 0 else ("thermal_smoke" if district.id == "ember-valley" and s_idx == 1 else "air_quality")
            sensor = SyntheticSensor(
                id=sensor_id,
                name=f"{neighbourhood} Station {s_idx + 1}",
                district_id=district.id,
                district_name=district.name,
                neighbourhood=neighbourhood,
                latitude=lat,
                longitude=lon,
                sensor_type=sensor_type,
                operational_status="active",
                data_quality_status="simulated",
                baseline_pm25=round(district.base_pm25 + rng.uniform(-3.0, 4.0), 1),
                baseline_pm10=round(district.base_pm10 + rng.uniform(-5.0, 6.0), 1),
                is_enabled=True,
                last_reading_at=now,
                created_at=now - timedelta(days=30),
            )
            sensors.append(sensor)
            db.add(sensor)

    db.flush()

    # 4. Seed 160 Synthetic Residential Users (20 per district, clustered near district sensors for proximity)
    users: list[SyntheticUser] = []
    for u_idx in range(160):
        sensor_ref = sensors[u_idx % len(sensors)]
        district = DISTRICT_BY_ID[sensor_ref.district_id]
        neighbourhood = sensor_ref.neighbourhood
        lat = round(sensor_ref.latitude + rng.uniform(-0.022, 0.022), 5)
        lon = round(sensor_ref.longitude + rng.uniform(-0.025, 0.025), 5)
        radius = rng.choice([1.0, 3.0, 3.0, 5.0])
        user = SyntheticUser(
            id=f"USR-{u_idx + 1:03d}",
            display_name=f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}",
            district_id=district.id,
            neighbourhood=neighbourhood,
            latitude=lat,
            longitude=lon,
            alert_radius_km=radius,
            vulnerability_group=rng.choice(VULNERABILITY_GROUPS),
            created_at=now - timedelta(days=30),
        )
        users.append(user)
        db.add(user)

    # 5. Seed 30 days of Historical Environmental Readings
    # 30 days * 8 representative readings/day + latest 32 sensor readings = 272 readings (>= 100 historical, >= 100 AQ)
    readings_count = 0
    for day_offset in range(30, 0, -1):
        day_ts = now - timedelta(days=day_offset)
        # 6-hour intervals across a subset of 8 sensors (1 per district) -> 8 * 30 = 240 historical records
        for d_idx in range(len(DISTRICTS)):
            sensor = sensors[d_idx * 4]
            # Add a couple of historical synthetic pollution waves around days 18 and 7
            wave = 0.0
            if 16 <= day_offset <= 19 and sensor.district_id in ("industrial-arc", "nova-city"):
                wave = 55.0 - abs(day_offset - 17.5) * 18.0
            elif 6 <= day_offset <= 8 and sensor.district_id in ("ember-valley", "northstar"):
                wave = 42.0 - abs(day_offset - 7) * 14.0

            pm25 = round(max(4.0, sensor.baseline_pm25 + wave + rng.gauss(0, 4.5)), 2)
            pm10 = round(max(8.0, sensor.baseline_pm10 + wave * 1.45 + rng.gauss(0, 7.0)), 2)
            obs_ts = day_ts + timedelta(hours=rng.randint(0, 5))
            db.add(
                EnvironmentalReading(
                    id=f"RD-HIST-{day_offset:02d}-{d_idx:02d}-{rng.randint(100,999)}",
                    sensor_id=sensor.id,
                    district_id=sensor.district_id,
                    timestamp=obs_ts,
                    observation_time=obs_ts,
                    generated_time=obs_ts + timedelta(seconds=2),
                    pm25=pm25,
                    pm10=pm10,
                    aqi=compute_synthetic_aqi(pm25, pm10),
                    temperature=round(24.0 + rng.uniform(-4.0, 8.0), 1),
                    humidity=round(52.0 + rng.uniform(-15.0, 22.0), 1),
                    wind_speed=round(rng.uniform(4.0, 18.0), 1),
                    wind_direction=round(rng.uniform(0.0, 359.0), 1),
                    data_quality_status="simulated",
                    tick_number=0,
                )
            )
            readings_count += 1

    # Latest readings for all 32 sensors at `now`
    for sensor in sensors:
        pm25 = round(max(5.0, sensor.baseline_pm25 + rng.gauss(0, 3.0)), 2)
        pm10 = round(max(10.0, sensor.baseline_pm10 + rng.gauss(0, 5.0)), 2)
        db.add(
            EnvironmentalReading(
                id=f"RD-INIT-{sensor.id}",
                sensor_id=sensor.id,
                district_id=sensor.district_id,
                timestamp=now,
                observation_time=now,
                generated_time=now,
                pm25=pm25,
                pm10=pm10,
                aqi=compute_synthetic_aqi(pm25, pm10),
                temperature=round(26.5 + rng.uniform(-2.0, 3.0), 1),
                humidity=round(48.0 + rng.uniform(-8.0, 10.0), 1),
                wind_speed=round(rng.uniform(6.0, 14.0), 1),
                wind_direction=round(225.0 + rng.uniform(-20.0, 20.0), 1),
                data_quality_status="simulated",
                tick_number=0,
            )
        )
        readings_count += 1

    # 6. Seed 60 Fictional Fire Observations (>= 50 required) spread across India regions
    fire_count = 0
    fire_districts = ["ember-valley", "northstar", "industrial-arc", "greenfield", "riverside", "willow-park"]
    for f_idx in range(60):
        d_id = fire_districts[f_idx % len(fire_districts)]
        district = DISTRICT_BY_ID[d_id]
        # Cluster recent observations in multiple regions across India
        if f_idx < 18:
            lat = round(district.center_lat + rng.gauss(0, 0.015), 5)
            lon = round(district.center_lon + rng.gauss(0, 0.015), 5)
            obs_time = now - timedelta(minutes=rng.randint(10, 180))
            frp = round(rng.uniform(12.0, 48.0), 1)
            conf = rng.choice(["nominal", "high"])
        else:
            lat = round(district.center_lat + rng.uniform(-0.35, 0.35), 5)
            lon = round(district.center_lon + rng.uniform(-0.38, 0.38), 5)
            obs_time = now - timedelta(days=rng.randint(1, 28), hours=rng.randint(0, 23))
            frp = round(rng.uniform(5.0, 35.0), 1)
            conf = rng.choice(["low", "nominal", "high"])

        db.add(
            FireObservation(
                id=f"FIRE-{f_idx + 1:04d}",
                district_id=district.id,
                district_name=district.name,
                latitude=lat,
                longitude=lon,
                frp=frp,
                confidence=conf,
                cluster_id=1 if f_idx < 8 else (2 if f_idx < 14 else None),
                observation_time=obs_time,
                generated_time=obs_time,
                data_quality_status="simulated",
                tick_number=0,
            )
        )
        fire_count += 1

    # 7. Seed 24 Fictional Incidents (>= 20 required): 16 resolved historical + 8 active/monitoring spread across all 8 India regions
    incidents: list[Incident] = []
    categories = ["air_quality", "fire", "multi_hazard"]
    for inc_idx in range(24):
        district = DISTRICTS[inc_idx % len(DISTRICTS)]
        neighbourhood = district.neighbourhoods[inc_idx % len(district.neighbourhoods)]
        sensor = sensors[(inc_idx % len(DISTRICTS)) * 4 + (inc_idx % 4)]
        is_recent_active = inc_idx >= 16
        if is_recent_active:
            score = round(rng.uniform(32.0, 82.0), 1)  # Spread across Elevated, High, Critical
            sev_lvl, sev_lbl = severity_from_score(score)
            status = "active" if sev_lvl >= 3 else "monitoring"
            rec_status = "ongoing" if sev_lvl >= 3 else "monitoring"
            detected_at = now - timedelta(hours=rng.randint(1, 4))
            resolved_at = None
        else:
            score = round(rng.uniform(22.0, 86.0), 1)
            sev_lvl, sev_lbl = severity_from_score(score)
            status = "resolved"
            rec_status = "recovered"
            detected_at = now - timedelta(days=28 - inc_idx, hours=rng.randint(1, 8))
            resolved_at = detected_at + timedelta(hours=rng.randint(4, 18))

        cat = categories[inc_idx % len(categories)]
        pm25_peak = round(35.0 + score * 1.3, 1)
        pm10_peak = round(60.0 + score * 1.9, 1)
        inc_id = f"INC-SIM-{inc_idx + 1:03d}"
        inc = Incident(
            id=inc_id,
            title=f"Simulated {cat.replace('_', ' ').title()} Event — {neighbourhood}",
            category=cat,
            district_id=district.id,
            district_name=district.name,
            neighbourhood=neighbourhood,
            latitude=sensor.latitude,
            longitude=sensor.longitude,
            severity_level=sev_lvl,
            severity_label=sev_lbl,
            priority_score=score,
            status=status,
            recovery_status=rec_status,
            primary_sensor_id=sensor.id,
            related_sensor_ids=[sensor.id],
            factor_breakdown={
                "air_quality_intensity": round(score * 0.30, 1),
                "fire_hotspot_density": round(score * 0.20, 1),
                "residential_proximity": round(score * 0.20, 1),
                "wind_alignment": round(score * 0.15, 1),
                "persistence_and_trend": round(score * 0.15, 1),
            },
            explanation=(
                f"Simulated incident in {district.name} ({neighbourhood}). "
                f"Investigation priority {score:.1f}/100 ({sev_lbl}) based on synthetic particulate "
                f"readings (peak PM2.5 {pm25_peak} µg/m³) and simulated spatial proximity."
            ),
            timeline=[
                {
                    "timestamp": detected_at.isoformat(),
                    "event": "Simulated incident detected",
                    "severity_level": sev_lvl,
                }
            ]
            + (
                [
                    {
                        "timestamp": resolved_at.isoformat(),
                        "event": "Simulated conditions returned to baseline (recovered)",
                        "severity_level": 1,
                    }
                ]
                if resolved_at
                else []
            ),
            affected_users_count=rng.randint(4, 18),
            nearest_user_km=round(rng.uniform(0.3, 2.4), 2),
            pm25_peak=pm25_peak,
            pm10_peak=pm10_peak,
            wind_alignment=rng.choice(["potentially_aligned", "weakly_aligned", "not_aligned"]),
            detected_at=detected_at,
            updated_at=resolved_at or now,
            resolved_at=resolved_at,
            data_quality_status="simulated",
        )
        incidents.append(inc)
        db.add(inc)

    # 8. Seed 10 Historical Editions (immutable snapshots)
    editions_count = 0
    for ed_num in range(1, 11):
        pub_at = now - timedelta(days=10 - ed_num)
        sample_incs = incidents[ed_num : ed_num + 3]
        max_sev = max((i.severity_level for i in sample_incs), default=1)
        is_quiet = max_sev <= 1
        edition = HistoricalEdition(
            edition_number=ed_num,
            headline=(
                f"Edition #{ed_num}: Nova City Synthetic All-Clear"
                if is_quiet
                else f"Edition #{ed_num}: Simulated {sample_incs[0].severity_label} Watch in {sample_incs[0].district_name}"
            ),
            summary=(
                "Synthetic historical situation report recording simulated sensor readings, "
                "cluster detections, and severity classifications at publication time."
            ),
            max_severity_level=max_sev,
            is_quiet_day=is_quiet,
            scenario="normal",
            tick_number=0,
            active_incidents_count=len(sample_incs),
            sensors_reporting=len(sensors),
            sensors_total=len(sensors),
            avg_pm25=round(22.0 + rng.uniform(-3.0, 12.0), 1),
            avg_pm10=round(41.0 + rng.uniform(-5.0, 18.0), 1),
            watchlist=[
                {"district": "Industrial Arc", "metric": "PM2.5", "note": "Approaching elevated band in simulated baseline"}
            ],
            diff_summary={"new": 1, "escalated": 0, "resolved": 1 if ed_num > 1 else 0},
            severity_config={"pm25_elevated": 35.0, "pm25_high": 75.0, "pm25_critical": 150.0},
            notes="SYNTHETIC DEMO ENVIRONMENT — ALL DATA IS SIMULATED. Historical edition is immutable.",
            published_at=pub_at,
        )
        db.add(edition)
        db.flush()

        for inc in sample_incs:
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
                    figures={"pm25_peak": inc.pm25_peak, "pm10_peak": inc.pm10_peak},
                )
            )
        editions_count += 1

    db.commit()
    return {
        "sensors": len(sensors),
        "users": len(users),
        "readings": readings_count,
        "fires": fire_count,
        "incidents": len(incidents),
        "editions": editions_count,
    }
