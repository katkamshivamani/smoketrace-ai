"""WeatherAPI.com forecast client for SmokeTrace AI.

Replaces Open-Meteo with https://api.weatherapi.com/v1/forecast.json while
preserving the internal WeatherRecord schema and Person 3 wind math compatibility.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from app.config import settings
from app.schemas.observations import FetchResult, SourceMeta, WeatherRecord
from app.services.cache import get_cached_data, set_cached_data
from app.services.common import build_source_meta, is_valid_coordinate, safe_http_get


def grid_round_point(lat: float, lon: float, precision: int = 1) -> Tuple[float, float]:
    """Round coordinates to 0.1 degree grid for spatial caching."""
    return round(float(lat), precision), round(float(lon), precision)


def calculate_wind_toward(wind_deg: float) -> float:
    """Calculate direction TOWARD which wind blows from meteorological FROM degrees."""
    return round((wind_deg + 180.0) % 360.0, 1)


def get_weather(
    points: List[Tuple[float, float]],
) -> FetchResult[WeatherRecord]:
    """Fetch current & forecast weather from WeatherAPI.com for a list of (lat, lon) points."""
    fetched_at = datetime.now(timezone.utc)

    valid_points: List[Tuple[float, float]] = []
    grid_points: List[Tuple[float, float]] = []
    seen_grid = set()

    for p in points:
        if isinstance(p, (list, tuple)) and len(p) >= 2:
            lat, lon = p[0], p[1]
            if is_valid_coordinate(lat, lon):
                g_pt = grid_round_point(lat, lon)
                if g_pt not in seen_grid:
                    seen_grid.add(g_pt)
                    valid_points.append((float(lat), float(lon)))
                    grid_points.append(g_pt)

    if not valid_points:
        valid_points = [(28.61, 77.21)]

    api_key = (settings.WEATHERAPI_KEY or "").strip()
    if not api_key:
        meta = SourceMeta(
            source="WeatherAPI",
            status="unavailable",
            fetched_at=fetched_at,
            record_count=0,
            error="WEATHERAPI_KEY is not configured in backend environment.",
        )
        return FetchResult(meta=meta, records=[])

    cache_key = f"weatherapi_{sorted(grid_points)}"
    cached_dict = get_cached_data(cache_key, settings.CACHE_TTL_WEATHER_SEC)
    if cached_dict and "records" in cached_dict:
        cached_records = [WeatherRecord(**r) for r in cached_dict["records"]]
        if cached_records:
            meta = build_source_meta(
                source="WeatherAPI",
                records=cached_records,
                fetched_at=fetched_at,
                delay_threshold_hours=settings.WEATHER_DELAY_THRESHOLD_HOURS,
                is_cached_fallback=False,
            )
            return FetchResult(meta=meta, records=cached_records)

    url = "https://api.weatherapi.com/v1/forecast.json"
    records: List[WeatherRecord] = []
    warnings: List[str] = []
    last_error: Optional[str] = None

    for lat, lon in valid_points:
        params = {
            "key": api_key,
            "q": f"{lat},{lon}",
            "days": 1,
            "aqi": "no",
            "alerts": "no",
        }
        resp, err = safe_http_get(url, params=params)
        if err or not resp or resp.status_code != 200:
            last_error = err or (f"HTTP {resp.status_code}" if resp else "WeatherAPI request failed")
            warnings.append(f"Point ({lat}, {lon}): {last_error}")
            continue

        try:
            payload = resp.json()
            current = payload.get("current") or {}
            loc = payload.get("location") or {}
            forecast_days = (payload.get("forecast") or {}).get("forecastday") or []
            day_summary = (forecast_days[0].get("day") or {}) if forecast_days else {}

            epoch = current.get("last_updated_epoch")
            if epoch is not None:
                obs_time = datetime.fromtimestamp(float(epoch), tz=timezone.utc)
            else:
                obs_time = fetched_at

            wind_deg = current.get("wind_degree")
            wind_toward = calculate_wind_toward(float(wind_deg)) if wind_deg is not None else None

            raw_extra: Dict[str, Any] = {
                "location_name": loc.get("name"),
                "region": loc.get("region"),
                "country": loc.get("country"),
                "relative_humidity_2m": current.get("humidity"),
                "wind_dir_compass": current.get("wind_dir"),
                "wind_gusts_kph": current.get("gust_kph"),
                "cloud_cover": current.get("cloud"),
                "condition_text": (current.get("condition") or {}).get("text"),
                "last_updated": current.get("last_updated"),
                "forecast": {
                    "date": forecast_days[0].get("date") if forecast_days else None,
                    "maxtemp_c": day_summary.get("maxtemp_c"),
                    "mintemp_c": day_summary.get("mintemp_c"),
                    "daily_chance_of_rain": day_summary.get("daily_chance_of_rain"),
                    "condition_text": (day_summary.get("condition") or {}).get("text"),
                }
                if forecast_days
                else None,
            }

            records.append(
                WeatherRecord(
                    source="WeatherAPI",
                    latitude=float(loc.get("lat", lat)),
                    longitude=float(loc.get("lon", lon)),
                    observation_time=obs_time,
                    temperature_2m=current.get("temp_c"),
                    wind_speed_10m=current.get("wind_kph"),
                    wind_direction_10m=float(wind_deg) if wind_deg is not None else None,
                    wind_toward_deg=wind_toward,
                    precipitation=current.get("precip_mm"),
                    raw=raw_extra,
                )
            )
        except Exception as exc:
            warnings.append(f"Parse error at ({lat}, {lon}): {exc}")

    if records:
        set_cached_data(cache_key, {"records": [r.model_dump(mode="json") for r in records]})
        meta = build_source_meta(
            source="WeatherAPI",
            records=records,
            fetched_at=fetched_at,
            delay_threshold_hours=settings.WEATHER_DELAY_THRESHOLD_HOURS,
            warnings=warnings,
        )
        return FetchResult(meta=meta, records=records)

    # Stale cache fallback if live failed
    stale_cache = get_cached_data(cache_key, 86400 * 7)
    if stale_cache and "records" in stale_cache:
        stale_records = [WeatherRecord(**r) for r in stale_cache["records"]]
        meta = build_source_meta(
            source="WeatherAPI",
            records=stale_records,
            fetched_at=fetched_at,
            delay_threshold_hours=settings.WEATHER_DELAY_THRESHOLD_HOURS,
            is_cached_fallback=True,
            warnings=warnings,
            error=last_error,
        )
        return FetchResult(meta=meta, records=stale_records)

    meta = SourceMeta(
        source="WeatherAPI",
        status="unavailable",
        fetched_at=fetched_at,
        record_count=0,
        warnings=warnings,
        error=last_error or "WeatherAPI returned no records.",
    )
    return FetchResult(meta=meta, records=[])
