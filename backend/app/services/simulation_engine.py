"""Real-time synthetic simulation engine with deterministic ticks & WS/SSE broadcast."""
from __future__ import annotations

import asyncio
import random
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from fastapi import WebSocket
from sqlalchemy.orm import Session

from app.config import settings
from app.db.database import session_scope
from app.db.models import (
    EnvironmentalReading,
    FireObservation,
    Incident,
    SimulationState,
    SyntheticSensor,
    SyntheticUser,
)
from app.ml.anomaly_engine import run_ml_cycle
from app.services.edition_service import publish_edition
from app.services.geospatial import evaluate_wind_alignment, find_nearby_users
from app.services.mock_environment import DISTRICT_BY_ID, SCENARIOS
from app.services.notification_engine import (
    dispatch_incident_notifications,
    dispatch_recovery_notifications,
)
from app.services.priority_scoring import calculate_priority_score
from app.services.synthetic_data import compute_synthetic_aqi, seed_synthetic_database


class ConnectionManager:
    """Manages active WebSocket & SSE subscribers for live simulation updates."""

    def __init__(self) -> None:
        self.websockets: list[WebSocket] = []
        self.sse_queues: list[asyncio.Queue] = []

    async def connect_ws(self, ws: WebSocket) -> None:
        await ws.accept()
        self.websockets.append(ws)

    def disconnect_ws(self, ws: WebSocket) -> None:
        if ws in self.websockets:
            self.websockets.remove(ws)

    def subscribe_sse(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=20)
        self.sse_queues.append(q)
        return q

    def unsubscribe_sse(self, q: asyncio.Queue) -> None:
        if q in self.sse_queues:
            self.sse_queues.remove(q)

    async def broadcast(self, payload: dict[str, Any]) -> None:
        dead_ws: list[WebSocket] = []
        for ws in list(self.websockets):
            try:
                await ws.send_json(payload)
            except Exception:
                dead_ws.append(ws)
        for ws in dead_ws:
            self.disconnect_ws(ws)

        for q in list(self.sse_queues):
            if q.full():
                try:
                    q.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            try:
                q.put_nowait(payload)
            except asyncio.QueueFull:
                pass


ws_manager = ConnectionManager()


def _scenario_wind(scenario: str, rng: random.Random) -> tuple[float, float]:
    """Return (wind_speed_kmh, wind_from_deg) appropriate for the scenario."""
    if scenario == "high_wind_fire":
        # Blowing FROM NE (45 deg) TOWARD SW (225 deg, Ember Valley -> Nova City Core)
        return round(rng.uniform(26.0, 38.0), 1), round(45.0 + rng.uniform(-10.0, 10.0), 1)
    if scenario == "sudden_spike":
        return round(rng.uniform(3.0, 7.0), 1), round(rng.uniform(110.0, 160.0), 1)
    return round(rng.uniform(7.0, 16.0), 1), round(rng.uniform(180.0, 270.0), 1)


def execute_simulation_tick(db: Session, run_ml: bool = True) -> dict[str, Any]:
    """Advance the synthetic simulation by one deterministic tick."""
    sim_state = db.query(SimulationState).filter(SimulationState.id == 1).first()
    if not sim_state:
        seed_synthetic_database(db)
        sim_state = db.query(SimulationState).filter(SimulationState.id == 1).first()

    sim_state.tick_count += 1
    tick = sim_state.tick_count
    scenario = sim_state.scenario
    intensity = max(0.2, sim_state.intensity)
    rng = random.Random(sim_state.seed * 10000 + tick)

    now = datetime.now(timezone.utc).replace(microsecond=0)
    sim_time = (sim_state.simulated_time or now) + timedelta(minutes=int(15 * sim_state.speed_multiplier))
    sim_state.simulated_time = sim_time
    sim_state.last_tick_at = now

    sensors = db.query(SyntheticSensor).order_by(SyntheticSensor.id).all()
    users = db.query(SyntheticUser).all()
    wind_speed, wind_dir = _scenario_wind(scenario, rng)

    readings_created = 0
    fires_created = 0
    new_notifications_count = 0

    # 1. Generate FireObservations for fire scenarios
    if scenario in ("localised_fire", "multiple_fires", "high_wind_fire", "multi_hazard"):
        burst_count = 3 if scenario == "localised_fire" else 5
        target_districts = ["ember-valley"] if scenario in ("localised_fire", "high_wind_fire") else ["ember-valley", "northstar"]
        for b in range(burst_count):
            d_id = target_districts[b % len(target_districts)]
            dist = DISTRICT_BY_ID[d_id]
            drift_lat = -0.004 * (tick % 5) if scenario == "high_wind_fire" else 0.0
            drift_lon = -0.004 * (tick % 5) if scenario == "high_wind_fire" else 0.0
            obs = FireObservation(
                id=f"FIRE-T{tick}-{b}-{rng.randint(100,999)}",
                district_id=dist.id,
                district_name=dist.name,
                latitude=round(dist.center_lat + drift_lat + rng.gauss(0, 0.006), 5),
                longitude=round(dist.center_lon + drift_lon + rng.gauss(0, 0.006), 5),
                frp=round(rng.uniform(18.0, 58.0) * intensity, 1),
                confidence=rng.choice(["nominal", "high"]),
                observation_time=sim_time,
                generated_time=now,
                data_quality_status="simulated",
                tick_number=tick,
            )
            db.add(obs)
            fires_created += 1

    # 2. Generate EnvironmentalReading for each sensor
    latest_readings_map: dict[str, EnvironmentalReading] = {}
    for idx, sensor in enumerate(sensors):
        if not sensor.is_enabled or sensor.operational_status == "disabled":
            sensor.data_quality_status = "unavailable"
            continue

        # Scenario-specific malfunction / delayed behavior
        if scenario == "sensor_malfunction" and idx % 5 == 0:
            sensor.operational_status = "malfunction"
            sensor.data_quality_status = "unavailable"
            db.add(
                EnvironmentalReading(
                    id=f"RD-T{tick}-{sensor.id}",
                    sensor_id=sensor.id,
                    district_id=sensor.district_id,
                    timestamp=sim_time,
                    observation_time=sim_time,
                    generated_time=now,
                    pm25=None,
                    pm10=None,
                    aqi=None,
                    temperature=None,
                    humidity=None,
                    wind_speed=wind_speed,
                    wind_direction=wind_dir,
                    data_quality_status="unavailable",
                    tick_number=tick,
                )
            )
            continue

        if scenario == "missing_delayed" and idx % 4 == 0:
            sensor.operational_status = "delayed"
            sensor.data_quality_status = "delayed"
            delayed_ts = sim_time - timedelta(hours=3)
            pm25_val = round(max(5.0, sensor.baseline_pm25 + rng.gauss(0, 3.0)), 2)
            pm10_val = round(max(10.0, sensor.baseline_pm10 + rng.gauss(0, 5.0)), 2)
            rd = EnvironmentalReading(
                id=f"RD-T{tick}-{sensor.id}",
                sensor_id=sensor.id,
                district_id=sensor.district_id,
                timestamp=delayed_ts,
                observation_time=delayed_ts,
                generated_time=now,
                pm25=pm25_val,
                pm10=pm10_val,
                aqi=compute_synthetic_aqi(pm25_val, pm10_val),
                temperature=round(25.0 + rng.uniform(-2.0, 4.0), 1),
                humidity=round(50.0 + rng.uniform(-10.0, 10.0), 1),
                wind_speed=wind_speed,
                wind_direction=wind_dir,
                data_quality_status="delayed",
                tick_number=tick,
            )
            db.add(rd)
            latest_readings_map[sensor.id] = rd
            readings_created += 1
            continue

        if sensor.operational_status == "malfunction":
            # Explicitly malfunctioning sensor stays unavailable until repaired
            continue

        # Compute scenario PM2.5 / PM10 delta
        delta = 0.0
        if scenario == "gradual_worsening" and sensor.district_id in ("industrial-arc", "nova-city"):
            delta = min(135.0, tick * 12.5 * intensity)
        elif scenario == "sudden_spike" and sensor.district_id in ("industrial-arc", "nova-city"):
            delta = rng.uniform(75.0, 145.0) * intensity
        elif scenario == "localised_fire" and sensor.district_id == "ember-valley":
            delta = rng.uniform(60.0, 110.0) * intensity
        elif scenario == "multiple_fires" and sensor.district_id in ("ember-valley", "northstar"):
            delta = rng.uniform(65.0, 125.0) * intensity
        elif scenario == "high_wind_fire" and sensor.district_id in ("ember-valley", "nova-city", "riverside"):
            delta = rng.uniform(70.0, 135.0) * intensity
        elif scenario == "multi_hazard" and sensor.district_id in ("ember-valley", "industrial-arc", "nova-city"):
            delta = rng.uniform(85.0, 165.0) * intensity
        elif scenario == "recovery":
            delta = max(0.0, 18.0 - tick * 5.0)

        pm25 = round(max(4.0, sensor.baseline_pm25 + delta + rng.gauss(0, 3.5)), 2)
        pm10 = round(max(8.0, sensor.baseline_pm10 + delta * 1.45 + rng.gauss(0, 5.5)), 2)
        aqi = compute_synthetic_aqi(pm25, pm10)

        sensor.last_reading_at = sim_time
        sensor.data_quality_status = "simulated"
        rd = EnvironmentalReading(
            id=f"RD-T{tick}-{sensor.id}",
            sensor_id=sensor.id,
            district_id=sensor.district_id,
            timestamp=sim_time,
            observation_time=sim_time,
            generated_time=now,
            pm25=pm25,
            pm10=pm10,
            aqi=aqi,
            temperature=round(26.0 + (3.5 if delta > 50 else 0.0) + rng.uniform(-1.5, 2.5), 1),
            humidity=round(max(20.0, 52.0 - (12.0 if delta > 50 else 0.0) + rng.uniform(-5.0, 5.0)), 1),
            wind_speed=wind_speed,
            wind_direction=wind_dir,
            data_quality_status="simulated",
            tick_number=tick,
        )
        db.add(rd)
        latest_readings_map[sensor.id] = rd
        readings_created += 1

    db.flush()

    # 3. Run ML cycle (DBSCAN + Isolation Forest)
    ml_summary: dict[str, Any] = {}
    if run_ml:
        ml_summary = run_ml_cycle(db, persist_anomalies=True)

    # 4. Evaluate thresholds -> Create/Update Incidents & Trigger Proximity Notifications
    recent_fires = db.query(FireObservation).filter(FireObservation.tick_number >= max(0, tick - 2)).all()
    for sensor in sensors:
        rd = latest_readings_map.get(sensor.id)
        if not rd or rd.pm25 is None:
            continue

        existing_inc = (
            db.query(Incident)
            .filter(
                Incident.primary_sensor_id == sensor.id,
                Incident.status.in_(["active", "monitoring"]),
            )
            .first()
        )

        # Check recovery if below Elevated threshold
        if rd.pm25 < settings.PM25_ELEVATED and (rd.pm10 or 0.0) < settings.PM10_ELEVATED:
            if existing_inc:
                existing_inc.status = "resolved"
                existing_inc.recovery_status = "recovered"
                existing_inc.resolved_at = sim_time
                existing_inc.updated_at = sim_time
                tl = list(existing_inc.timeline or [])
                tl.append(
                    {
                        "timestamp": sim_time.isoformat(),
                        "event": f"Simulated recovery: PM2.5 dropped to {rd.pm25:.1f} µg/m³",
                        "severity_level": 1,
                    }
                )
                existing_inc.timeline = tl
                rec_notifs = dispatch_recovery_notifications(db, existing_inc, sensor)
                new_notifications_count += len(rec_notifs)
            continue

        # Elevated or higher -> score & create/update incident
        nearby_users = find_nearby_users(sensor.latitude, sensor.longitude, users, radius_km=sim_state.alert_radius_km)
        nearest_km = nearby_users[0]["distance_km"] if nearby_users else None
        local_fires = [f for f in recent_fires if f.district_id == sensor.district_id]
        total_frp = sum(f.frp or 0.0 for f in local_fires)

        wind_info = evaluate_wind_alignment(
            source_lat=sensor.latitude,
            source_lon=sensor.longitude,
            target_lat=24.00,
            target_lon=82.00,
            wind_from_deg=wind_dir,
            wind_speed_kmh=wind_speed,
        )

        scoring = calculate_priority_score(
            pm25=rd.pm25,
            pm10=rd.pm10,
            fire_hotspot_count=len(local_fires),
            total_frp=total_frp,
            nearest_user_km=nearest_km,
            affected_users_count=len(nearby_users),
            wind_alignment=wind_info["alignment"],
            wind_speed_kmh=wind_speed,
            affected_sensors_count=1,
            persistence_ticks=2 if existing_inc else 1,
            trend_rising=scenario in ("gradual_worsening", "sudden_spike", "multi_hazard"),
        )

        category = "multi_hazard" if local_fires and rd.pm25 >= settings.PM25_HIGH else ("fire" if local_fires else "air_quality")

        if existing_inc:
            prev_sev = existing_inc.severity_level
            existing_inc.severity_level = scoring["severity_level"]
            existing_inc.severity_label = scoring["severity_label"]
            existing_inc.priority_score = scoring["priority_score"]
            existing_inc.status = "active" if scoring["severity_level"] >= 3 else "monitoring"
            existing_inc.factor_breakdown = scoring["factor_breakdown"]
            existing_inc.explanation = scoring["explanation"]
            existing_inc.affected_users_count = len(nearby_users)
            existing_inc.nearest_user_km = nearest_km
            existing_inc.pm25_peak = max(existing_inc.pm25_peak or 0.0, rd.pm25)
            existing_inc.pm10_peak = max(existing_inc.pm10_peak or 0.0, rd.pm10 or 0.0)
            existing_inc.wind_alignment = wind_info["alignment"]
            existing_inc.updated_at = sim_time
            if scoring["severity_level"] != prev_sev:
                tl = list(existing_inc.timeline or [])
                tl.append(
                    {
                        "timestamp": sim_time.isoformat(),
                        "event": f"Severity changed from Level {prev_sev} to {scoring['severity_label']} ({scoring['priority_score']:.1f}/100)",
                        "severity_level": scoring["severity_level"],
                    }
                )
                existing_inc.timeline = tl
            inc_obj = existing_inc
        else:
            inc_obj = Incident(
                id=f"INC-T{tick}-{uuid.uuid4().hex[:6].upper()}",
                title=f"Simulated {category.replace('_', ' ').title()} Hazard — {sensor.neighbourhood}",
                category=category,
                district_id=sensor.district_id,
                district_name=sensor.district_name,
                neighbourhood=sensor.neighbourhood,
                latitude=sensor.latitude,
                longitude=sensor.longitude,
                severity_level=scoring["severity_level"],
                severity_label=scoring["severity_label"],
                priority_score=scoring["priority_score"],
                status="active" if scoring["severity_level"] >= 3 else "monitoring",
                recovery_status="ongoing",
                primary_sensor_id=sensor.id,
                related_sensor_ids=[sensor.id],
                factor_breakdown=scoring["factor_breakdown"],
                explanation=scoring["explanation"],
                timeline=[
                    {
                        "timestamp": sim_time.isoformat(),
                        "event": f"Simulated incident opened ({scoring['severity_label']}, PM2.5 {rd.pm25:.1f} µg/m³)",
                        "severity_level": scoring["severity_level"],
                    }
                ],
                affected_users_count=len(nearby_users),
                nearest_user_km=nearest_km,
                pm25_peak=rd.pm25,
                pm10_peak=rd.pm10,
                wind_alignment=wind_info["alignment"],
                detected_at=sim_time,
                updated_at=sim_time,
                data_quality_status=rd.data_quality_status,
            )
            db.add(inc_obj)
            db.flush()

        # Dispatch proximity notifications for High/Critical incidents
        if inc_obj.severity_level >= 3:
            sent = dispatch_incident_notifications(
                db=db,
                incident=inc_obj,
                sensor=sensor,
                triggering_parameter="pm25",
                triggering_value=rd.pm25,
                radius_km=sim_state.alert_radius_km,
            )
            new_notifications_count += len(sent)

    # 5. Publish immutable edition every EDITION_INTERVAL_TICKS
    edition_published: Optional[int] = None
    if tick % settings.EDITION_INTERVAL_TICKS == 0:
        ed = publish_edition(db, sim_state, reason=f"tick_{tick}_{scenario}")
        edition_published = ed.edition_number

    db.commit()

    return {
        "tick": tick,
        "scenario": scenario,
        "status": sim_state.status,
        "simulated_time": sim_time.isoformat(),
        "readings_created": readings_created,
        "fires_created": fires_created,
        "new_notifications": new_notifications_count,
        "edition_published": edition_published,
        "ml_persisted_anomalies": ml_summary.get("persisted_anomalies", 0),
    }


async def simulation_background_loop(stop_event: asyncio.Event) -> None:
    """Async background loop ticking the simulation when status == 'running'."""
    while not stop_event.is_set():
        interval = settings.DEFAULT_TICK_INTERVAL_SECONDS
        should_tick = False
        with session_scope() as db:
            st = db.query(SimulationState).filter(SimulationState.id == 1).first()
            if st:
                interval = max(1.0, st.tick_interval_seconds / max(0.25, st.speed_multiplier))
                should_tick = st.status == "running"

        if should_tick:
            try:
                with session_scope() as db:
                    tick_result = execute_simulation_tick(db, run_ml=True)
                await ws_manager.broadcast({"type": "simulation_tick", "data": tick_result})
            except Exception as exc:
                await ws_manager.broadcast({"type": "simulation_error", "error": str(exc)})

        try:
            await asyncio.wait_for(stop_event.wait(), timeout=interval)
        except asyncio.TimeoutError:
            continue
