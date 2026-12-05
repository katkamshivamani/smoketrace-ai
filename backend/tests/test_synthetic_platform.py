"""Comprehensive backend test suite for SmokeTrace AI synthetic platform."""
from __future__ import annotations

from app.db.database import session_scope
from app.db.models import HistoricalEdition, Incident, SyntheticSensor
from app.services.geospatial import haversine_km, wind_toward_deg, evaluate_wind_alignment
from app.services.notification_engine import dispatch_incident_notifications, dispatch_recovery_notifications
from app.services.priority_scoring import calculate_priority_score, check_banned_phrases
from app.services.synthetic_data import seed_synthetic_database


def test_health_endpoints(client):
    r1 = client.get("/api/health")
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["status"] == "healthy"
    assert d1["external_apis_enabled"] is False
    assert d1["disclosure"] == "LIVE ENVIRONMENTAL INTELLIGENCE"
    assert d1["sensors_registered"] >= 30

    r2 = client.get("/api/health/modules")
    assert r2.status_code == 200
    assert r2.json()["status"] == "ok"


def test_synthetic_baseline_counts(client):
    sensors = client.get("/api/data/sensors").json()["sensors"]
    assert len(sensors) >= 30

    recipients = client.get("/api/notifications/recipients").json()["recipients"]
    assert len(recipients) >= 150

    readings = client.get("/api/data/readings?limit=500").json()["readings"]
    assert len(readings) >= 100

    fires = client.get("/api/data/fire-observations?limit=200").json()["observations"]
    assert len(fires) >= 50

    incidents = client.get("/api/incidents?limit=100").json()["incidents"]
    assert len(incidents) >= 20

    editions = client.get("/api/editions").json()["editions"]
    assert len(editions) >= 10


def test_geospatial_haversine_and_wind():
    # Identical points -> 0 km
    assert haversine_km(24.0, 82.0, 24.0, 82.0) == 0.0
    # ~1 degree lat ~ 111.19 km
    dist = haversine_km(24.0, 82.0, 25.0, 82.0)
    assert 110.0 < dist < 112.5
    assert wind_toward_deg(45.0) == 225.0
    align = evaluate_wind_alignment(24.08, 82.08, 24.00, 82.00, wind_from_deg=45.0, wind_speed_kmh=20.0)
    assert align["alignment"] == "potentially_aligned"


def test_priority_scoring_and_banned_phrases():
    res = calculate_priority_score(
        pm25=165.0,
        pm10=260.0,
        fire_hotspot_count=6,
        total_frp=120.0,
        nearest_user_km=0.5,
        affected_users_count=12,
        wind_alignment="potentially_aligned",
        wind_speed_kmh=22.0,
        affected_sensors_count=3,
        persistence_ticks=4,
        trend_rising=True,
    )
    assert res["severity_level"] == 4
    assert res["severity_label"] == "Critical"
    assert res["priority_score"] >= 75.0
    assert check_banned_phrases(res["explanation"]) == []


def test_ml_dbscan_and_isolation_forest(client):
    r_hotspots = client.get("/api/ml/hotspots")
    assert r_hotspots.status_code == 200
    assert "clusters" in r_hotspots.json()

    r_anom = client.post("/api/ml/anomalies/detect", json={"contamination": 0.15, "persist": True})
    assert r_anom.status_code == 200
    assert r_anom.json()["status"] == "success"
    assert r_anom.json()["training_sample_count"] >= 5

    r_status = client.get("/api/ml/status")
    assert r_status.status_code == 200
    assert r_status.json()["status"] == "ready"


def test_simulation_lifecycle_and_immutability(client):
    # Check initial edition 1
    ed1_before = client.get("/api/editions/1").json()

    assert client.post("/api/simulation/start").json()["status"] == "running"
    assert client.post("/api/simulation/pause").json()["status"] == "paused"
    assert client.post("/api/simulation/resume").json()["status"] == "running"
    assert client.post("/api/simulation/stop").json()["status"] == "stopped"

    # Switch scenario & run ticks
    sc = client.post("/api/simulation/scenario", json={"scenario": "sudden_spike", "intensity": 1.8})
    assert sc.status_code == 200
    assert sc.json()["scenario"] == "sudden_spike"

    t1 = client.post("/api/simulation/tick")
    assert t1.status_code == 200
    assert t1.json()["readings_created"] > 0

    # Verify Edition 1 remained immutable
    ed1_after = client.get("/api/editions/1").json()
    assert ed1_before["headline"] == ed1_after["headline"]
    assert ed1_before["snapshots"] == ed1_after["snapshots"]


def test_test_hazard_proximity_notifications_and_dedup(client):
    resp = client.post("/api/notifications/test-hazard", json={"pm25": 175.0, "pm10": 270.0, "radius_km": 3.5})
    assert resp.status_code == 200
    data = resp.json()
    assert data["severity_level"] == 4
    assert data["recipients_notified"] > 0
    inc_id = data["incident_id"]

    # Check notification centre & mark-as-read
    notifs = client.get("/api/notifications").json()["notifications"]
    assert len(notifs) > 0
    nid = notifs[0]["id"]
    assert client.patch(f"/api/notifications/{nid}/read").json()["is_read"] is True

    # Deduplication check: calling dispatch_incident_notifications again at same severity should send 0
    with session_scope() as db:
        inc = db.query(Incident).filter(Incident.id == inc_id).first()
        sensor = db.query(SyntheticSensor).filter(SyntheticSensor.id == inc.primary_sensor_id).first()
        dup = dispatch_incident_notifications(db, inc, sensor, "pm25", 175.0, radius_km=3.5)
        assert len(dup) == 0

        # Recovery notification check
        rec = dispatch_recovery_notifications(db, inc, sensor)
        assert len(rec) > 0


def test_sensor_failure_and_delayed_states(client):
    sensors = client.get("/api/sensors").json()["sensors"]
    sid = sensors[0]["id"]

    r_fail = client.patch(f"/api/sensors/{sid}", json={"operational_status": "malfunction"})
    assert r_fail.status_code == 200
    assert r_fail.json()["operational_status"] == "malfunction"
    assert r_fail.json()["data_quality_status"] == "unavailable"

    r_restore = client.patch(f"/api/sensors/{sid}", json={"operational_status": "active"})
    assert r_restore.status_code == 200
    assert r_restore.json()["operational_status"] == "active"


def test_analytics_archive_and_map_endpoints(client):
    assert client.get("/api/analytics/trends").status_code == 200
    assert client.get("/api/analytics/severity").status_code == 200
    assert client.get("/api/analytics/sensors").status_code == 200
    assert client.get("/api/analytics/notifications").status_code == 200
    assert client.get("/api/analytics/recovery").status_code == 200
    assert client.get("/api/archive").status_code == 200
    assert client.get("/api/archive/summary").status_code == 200
    assert client.get("/api/map/overview").status_code == 200
    assert client.get("/api/map/coverage").status_code == 200
    assert client.get("/api/scoring/summary").status_code == 200


def test_reset_deterministic_seed(client):
    r = client.post("/api/simulation/reset?seed=99")
    assert r.status_code == 200
    assert r.json()["seed"] == 99
    assert r.json()["tick_count"] == 0
