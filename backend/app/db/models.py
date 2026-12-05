"""SQLAlchemy ORM models for SmokeTrace AI synthetic platform."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


def utc_now() -> datetime:
    """Return current timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


class SyntheticSensor(Base):
    """Fictional environmental monitoring sensor station."""

    __tablename__ = "synthetic_sensors"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    district_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    district_name: Mapped[str] = mapped_column(String(128), nullable=False)
    neighbourhood: Mapped[str] = mapped_column(String(128), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    sensor_type: Mapped[str] = mapped_column(String(32), default="air_quality", nullable=False)
    operational_status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)
    data_quality_status: Mapped[str] = mapped_column(String(32), default="simulated", nullable=False)
    baseline_pm25: Mapped[float] = mapped_column(Float, default=22.0, nullable=False)
    baseline_pm10: Mapped[float] = mapped_column(Float, default=42.0, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_reading_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    readings: Mapped[list["EnvironmentalReading"]] = relationship(
        back_populates="sensor", cascade="all, delete-orphan"
    )


class SyntheticUser(Base):
    """Fictional residential user profile for proximity notification simulation."""

    __tablename__ = "synthetic_users"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    district_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    neighbourhood: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    alert_radius_km: Mapped[float] = mapped_column(Float, default=3.0, nullable=False)
    vulnerability_group: Mapped[str] = mapped_column(String(64), default="general", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class EnvironmentalReading(Base):
    """Synthetic sensor reading with explicit data quality status (never fake zeroes)."""

    __tablename__ = "environmental_readings"
    __table_args__ = (
        Index("ix_readings_sensor_time", "sensor_id", "observation_time"),
        Index("ix_readings_district_time", "district_id", "observation_time"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    sensor_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("synthetic_sensors.id", ondelete="CASCADE"), nullable=False
    )
    district_id: Mapped[str] = mapped_column(String(64), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    observation_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    generated_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    pm25: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    pm10: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    aqi: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    temperature: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    humidity: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    wind_speed: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    wind_direction: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    data_quality_status: Mapped[str] = mapped_column(String(32), default="simulated", nullable=False)
    tick_number: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    sensor: Mapped["SyntheticSensor"] = relationship(back_populates="readings")


class FireObservation(Base):
    """Fictional thermal / fire hotspot observation."""

    __tablename__ = "fire_observations"
    __table_args__ = (Index("ix_fire_obs_time", "observation_time"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    district_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    district_name: Mapped[str] = mapped_column(String(128), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    frp: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    confidence: Mapped[str] = mapped_column(String(16), default="nominal", nullable=False)
    cluster_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    observation_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    generated_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    data_quality_status: Mapped[str] = mapped_column(String(32), default="simulated", nullable=False)
    tick_number: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class Incident(Base):
    """Simulated environmental hazard incident with 1-4 severity and 0-100 priority score."""

    __tablename__ = "incidents"
    __table_args__ = (Index("ix_incidents_status_sev", "status", "severity_level"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)  # air_quality | fire | multi_hazard
    district_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    district_name: Mapped[str] = mapped_column(String(128), nullable=False)
    neighbourhood: Mapped[str] = mapped_column(String(128), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    severity_level: Mapped[int] = mapped_column(Integer, default=1, nullable=False)  # 1..4
    severity_label: Mapped[str] = mapped_column(String(32), default="Normal", nullable=False)
    priority_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)  # 0..100
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)  # active | monitoring | resolved
    recovery_status: Mapped[str] = mapped_column(String(32), default="ongoing", nullable=False)
    primary_sensor_id: Mapped[Optional[str]] = mapped_column(
        String(64), ForeignKey("synthetic_sensors.id", ondelete="SET NULL"), nullable=True
    )
    related_sensor_ids: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    factor_breakdown: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    timeline: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    affected_users_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    nearest_user_km: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    pm25_peak: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    pm10_peak: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    wind_alignment: Mapped[str] = mapped_column(String(32), default="unknown", nullable=False)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    data_quality_status: Mapped[str] = mapped_column(String(32), default="simulated", nullable=False)


class Anomaly(Base):
    """ML-detected anomaly record from Isolation Forest."""

    __tablename__ = "anomalies"
    __table_args__ = (Index("ix_anomalies_sensor_time", "sensor_id", "detected_at"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    sensor_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("synthetic_sensors.id", ondelete="CASCADE"), nullable=False
    )
    incident_id: Mapped[Optional[str]] = mapped_column(
        String(64), ForeignKey("incidents.id", ondelete="SET NULL"), nullable=True
    )
    parameter: Mapped[str] = mapped_column(String(16), default="pm25", nullable=False)
    measured_value: Mapped[float] = mapped_column(Float, nullable=False)
    baseline_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    anomaly_score: Mapped[float] = mapped_column(Float, nullable=False)
    classification: Mapped[str] = mapped_column(String(32), nullable=False)  # anomalous | normal | insufficient_data
    execution_mode: Mapped[str] = mapped_column(String(64), nullable=False)
    feature_values: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class Notification(Base):
    """Proximity-triggered notification for fictional residential recipients."""

    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_incident_user", "incident_id", "user_id"),
        Index("ix_notifications_created", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("synthetic_users.id", ondelete="CASCADE"), nullable=False
    )
    sensor_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("synthetic_sensors.id", ondelete="CASCADE"), nullable=False
    )
    incident_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False
    )
    notification_type: Mapped[str] = mapped_column(String(32), default="alert", nullable=False)  # alert | escalation | recovery
    triggering_parameter: Mapped[str] = mapped_column(String(16), default="pm25", nullable=False)
    triggering_value: Mapped[float] = mapped_column(Float, nullable=False)
    severity_level: Mapped[int] = mapped_column(Integer, nullable=False)
    severity_label: Mapped[str] = mapped_column(String(32), nullable=False)
    distance_km: Mapped[float] = mapped_column(Float, nullable=False)
    neighbourhood: Mapped[str] = mapped_column(String(128), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class UserReadStatus(Base):
    """Tracks per-user read timestamps for notifications."""

    __tablename__ = "user_read_statuses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    notification_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("notifications.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    user_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("synthetic_users.id", ondelete="CASCADE"), nullable=False
    )
    read_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class SimulationScenario(Base):
    """Configured simulation scenario metadata."""

    __tablename__ = "simulation_scenarios"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    default_intensity: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    config_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class SimulationState(Base):
    """Singleton state of the synthetic simulation engine."""

    __tablename__ = "simulation_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    status: Mapped[str] = mapped_column(String(32), default="paused", nullable=False)  # running | paused | stopped
    scenario: Mapped[str] = mapped_column(String(64), default="normal", nullable=False)
    seed: Mapped[int] = mapped_column(Integer, default=42, nullable=False)
    intensity: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    speed_multiplier: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    tick_interval_seconds: Mapped[float] = mapped_column(Float, default=5.0, nullable=False)
    tick_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    simulated_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    last_tick_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    alert_radius_km: Mapped[float] = mapped_column(Float, default=3.0, nullable=False)
    ml_status: Mapped[str] = mapped_column(String(32), default="ready", nullable=False)


class HistoricalEdition(Base):
    """Sentinel-inspired immutable newspaper-style situation report edition."""

    __tablename__ = "historical_editions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    edition_number: Mapped[int] = mapped_column(Integer, unique=True, nullable=False, index=True)
    headline: Mapped[str] = mapped_column(String(256), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    max_severity_level: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_quiet_day: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    scenario: Mapped[str] = mapped_column(String(64), nullable=False)
    tick_number: Mapped[int] = mapped_column(Integer, nullable=False)
    active_incidents_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sensors_reporting: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sensors_total: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    avg_pm25: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    avg_pm10: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    watchlist: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    diff_summary: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    severity_config: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    snapshots: Mapped[list["EditionSnapshot"]] = relationship(
        back_populates="edition", cascade="all, delete-orphan"
    )


class EditionSnapshot(Base):
    """Immutable snapshot of an incident as published in a specific HistoricalEdition."""

    __tablename__ = "edition_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    edition_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("historical_editions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    incident_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    district_name: Mapped[str] = mapped_column(String(128), nullable=False)
    neighbourhood: Mapped[str] = mapped_column(String(128), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    severity_level: Mapped[int] = mapped_column(Integer, nullable=False)
    severity_label: Mapped[str] = mapped_column(String(32), nullable=False)
    priority_score: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    figures: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    edition: Mapped["HistoricalEdition"] = relationship(back_populates="snapshots")


class PipelineLog(Base):
    """Persistent log of live API fetches, latency, delays, and 3-hour interval telemetry."""

    __tablename__ = "pipeline_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    logged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    region: Mapped[str] = mapped_column(String(64), default="all_india", nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    records_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    latest_observation_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    delay_hours: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class LiveTimeSlotLog(Base):
    """Stores 1-week (7-day) live API snapshots bucketed at 00, 03, 06, 09, 12, 15, 18, 21 hours."""

    __tablename__ = "live_time_slot_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)
    date_str: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    slot_hour: Mapped[int] = mapped_column(Integer, nullable=False, index=True)  # 0, 3, 6, 9, 12, 15, 18, 21
    slot_label: Mapped[str] = mapped_column(String(16), nullable=False)  # e.g. "03:00", "06:00", "09:00", "12:00"
    region: Mapped[str] = mapped_column(String(64), default="all_india", nullable=False)
    total_detections: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_clusters: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    aq_stations: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    anomalies_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    incidents_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    incidents_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    providers_status: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
