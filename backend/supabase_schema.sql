-- SmokeTrace AI — Supabase PostgreSQL Schema
-- Optional: SQLAlchemy init_db() also creates these tables automatically on startup.

CREATE TABLE IF NOT EXISTS pipeline_logs (
    id SERIAL PRIMARY KEY,
    logged_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    provider VARCHAR(32) NOT NULL,
    region VARCHAR(64) NOT NULL DEFAULT 'all_india',
    status VARCHAR(32) NOT NULL,
    latency_ms DOUBLE PRECISION,
    records_count INTEGER NOT NULL DEFAULT 0,
    latest_observation_at TIMESTAMPTZ,
    delay_hours DOUBLE PRECISION,
    error TEXT,
    details TEXT
);

CREATE INDEX IF NOT EXISTS ix_pipeline_logs_logged_at ON pipeline_logs (logged_at DESC);
CREATE INDEX IF NOT EXISTS ix_pipeline_logs_provider ON pipeline_logs (provider);

CREATE TABLE IF NOT EXISTS live_time_slot_logs (
    id SERIAL PRIMARY KEY,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    date_str VARCHAR(16) NOT NULL,
    slot_hour INTEGER NOT NULL,
    slot_label VARCHAR(16) NOT NULL,
    region VARCHAR(64) NOT NULL DEFAULT 'all_india',
    total_detections INTEGER NOT NULL DEFAULT 0,
    total_clusters INTEGER NOT NULL DEFAULT 0,
    aq_stations INTEGER NOT NULL DEFAULT 0,
    anomalies_count INTEGER NOT NULL DEFAULT 0,
    incidents_count INTEGER NOT NULL DEFAULT 0,
    incidents_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    providers_status JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS ix_live_time_slot_date_hour ON live_time_slot_logs (date_str DESC, slot_hour DESC);
