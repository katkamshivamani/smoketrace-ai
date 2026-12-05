"""Local synthetic configuration for SmokeTrace AI.

No external API keys, no Supabase, and no real-world data endpoints.
All coordinates belong to the fictional Nova City synthetic coordinate space.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parent.parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
DATA_DIR = BACKEND_DIR / "data"
FRONTEND_DIST_DIR = ROOT_DIR / "frontend" / "dist"


class Settings(BaseSettings):
    """Application settings loaded from local environment variables."""

    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "SmokeTrace AI"
    APP_ENV: str = "live"
    DEMO_DISCLOSURE: str = "LIVE ENVIRONMENTAL INTELLIGENCE"
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # Live Provider Configuration (loaded from .env, never hardcoded in frontend)
    USE_MOCK_DATA: bool = False
    NASA_FIRMS_MAP_KEY: str = ""
    OPENAQ_API_KEY: str = ""
    WEATHERAPI_KEY: str = ""
    HTTP_TIMEOUT_SEC: int = 15
    MAX_RETRIES: int = 2
    BACKOFF_FACTOR: float = 1.0
    CACHE_DIR: Path = DATA_DIR / "cache"
    CACHE_TTL_FIRES_SEC: int = 300
    CACHE_TTL_FIRE_SEC: int = 300
    CACHE_TTL_AQ_SEC: int = 300
    CACHE_TTL_WEATHER_SEC: int = 900
    FIRE_DELAY_THRESHOLD_HOURS: float = 3.0
    AQ_DELAY_THRESHOLD_HOURS: float = 2.0
    WEATHER_DELAY_THRESHOLD_HOURS: float = 3.0
    DEFAULT_BBOX: tuple[float, float, float, float] = (68.0, 6.0, 98.0, 36.0)

    @property
    def FIRMS_MAP_KEY(self) -> str:
        return self.NASA_FIRMS_MAP_KEY

    # Local SQLite database
    DATABASE_URL: str = f"sqlite:///{(DATA_DIR / 'smoketrace_synthetic.db').as_posix()}"

    # Simulation defaults
    DEFAULT_SEED: int = 42
    DEFAULT_TICK_INTERVAL_SECONDS: float = 5.0
    DEFAULT_SCENARIO: str = "normal"
    DEFAULT_INTENSITY: float = 1.0
    EDITION_INTERVAL_TICKS: int = 4

    # Geospatial & Scoring thresholds (fictional Nova City space centered around lat 24.0, lon 82.0)
    # Note: 24.0, 82.0 is used strictly as a local fictional coordinate origin for Haversine math
    MAP_CENTER_LAT: float = 24.00
    MAP_CENTER_LON: float = 82.00
    FULL_SCORE_DISTANCE_KM: float = 5.0
    ZERO_SCORE_DISTANCE_KM: float = 40.0

    # Severity thresholds (Level 1 Normal, 2 Elevated, 3 High, 4 Critical)
    PM25_ELEVATED: float = 35.0
    PM25_HIGH: float = 75.0
    PM25_CRITICAL: float = 150.0

    PM10_ELEVATED: float = 60.0
    PM10_HIGH: float = 150.0
    PM10_CRITICAL: float = 250.0

    # Notification proximity & cooldown
    DEFAULT_ALERT_RADIUS_KM: float = 3.0
    MAX_ALERT_RADIUS_KM: float = 5.0
    NOTIFICATION_COOLDOWN_SECONDS: int = 120


@lru_cache()
def get_settings() -> Settings:
    """Return cached Settings instance."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return Settings()


settings = get_settings()
