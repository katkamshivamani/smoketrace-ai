"""Geospatial intelligence, wind alignment, and proximity calculations.

Integrates Person 3's pure Haversine/bearing/wind math with nearest-user
proximity analysis and notification coverage circle generation.
"""
from __future__ import annotations

import math
from enum import Enum
from typing import Any, Optional

from app.db.models import SyntheticUser


EARTH_RADIUS_KM = 6371.0088


class WindAlignment(str, Enum):
    POTENTIALLY_ALIGNED = "potentially_aligned"
    WEAKLY_ALIGNED = "weakly_aligned"
    NOT_ALIGNED = "not_aligned"
    UNKNOWN = "unknown"


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance between two points in km (WGS84 mean radius)."""
    lat1_r = math.radians(lat1)
    lon1_r = math.radians(lon1)
    lat2_r = math.radians(lat2)
    lon2_r = math.radians(lon2)

    dlat = lat2_r - lat1_r
    dlon = lon2_r - lon1_r

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1_r) * math.cos(lat2_r) * math.sin(dlon / 2) ** 2
    )
    c = 2 * math.asin(min(1.0, math.sqrt(a)))
    return EARTH_RADIUS_KM * c


def initial_bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate initial bearing from point 1 to point 2 in degrees (0-360)."""
    lat1_r = math.radians(lat1)
    lat2_r = math.radians(lat2)
    dlon_r = math.radians(lon2 - lon1)

    y = math.sin(dlon_r) * math.cos(lat2_r)
    x = math.cos(lat1_r) * math.sin(lat2_r) - math.sin(lat1_r) * math.cos(lat2_r) * math.cos(dlon_r)

    bearing = math.degrees(math.atan2(y, x))
    return (bearing + 360.0) % 360.0


def wind_toward_deg(wind_from_deg: float) -> float:
    """Convert meteorological wind direction FROM to travel direction TOWARD."""
    return (wind_from_deg + 180.0) % 360.0


def angular_difference_deg(a: float, b: float) -> float:
    """Smallest angular difference between two bearings in degrees (0-180)."""
    diff = abs(a - b) % 360.0
    return min(diff, 360.0 - diff)


def classify_alignment(angle_deg: Optional[float], speed_kmh: Optional[float]) -> WindAlignment:
    """Classify wind alignment based on angle and wind speed."""
    if angle_deg is None or speed_kmh is None:
        return WindAlignment.UNKNOWN
    if speed_kmh < 2.0:
        return WindAlignment.WEAKLY_ALIGNED if angle_deg <= 45.0 else WindAlignment.NOT_ALIGNED
    if angle_deg <= 30.0:
        return WindAlignment.POTENTIALLY_ALIGNED
    if angle_deg <= 60.0:
        return WindAlignment.WEAKLY_ALIGNED
    return WindAlignment.NOT_ALIGNED


def evaluate_wind_alignment(
    source_lat: float,
    source_lon: float,
    target_lat: float,
    target_lon: float,
    wind_from_deg: Optional[float],
    wind_speed_kmh: Optional[float],
) -> dict[str, Any]:
    """Compute bearing, wind travel direction, angular offset, and alignment class."""
    if wind_from_deg is None or wind_speed_kmh is None:
        return {
            "alignment": WindAlignment.UNKNOWN.value,
            "angle_diff_deg": None,
            "bearing_deg": round(initial_bearing_deg(source_lat, source_lon, target_lat, target_lon), 1),
            "wind_toward_deg": None,
        }
    bearing = initial_bearing_deg(source_lat, source_lon, target_lat, target_lon)
    toward = wind_toward_deg(wind_from_deg)
    diff = angular_difference_deg(bearing, toward)
    alignment = classify_alignment(diff, wind_speed_kmh)
    return {
        "alignment": alignment.value,
        "angle_diff_deg": round(diff, 1),
        "bearing_deg": round(bearing, 1),
        "wind_toward_deg": round(toward, 1),
    }


def find_nearby_users(
    lat: float,
    lon: float,
    users: list[SyntheticUser],
    radius_km: float = 3.0,
) -> list[dict[str, Any]]:
    """Return all synthetic users within `radius_km` (or user's personal alert radius), sorted nearest-first."""
    matches: list[dict[str, Any]] = []
    for user in users:
        dist = haversine_km(lat, lon, user.latitude, user.longitude)
        effective_radius = max(radius_km, user.alert_radius_km or radius_km)
        if dist <= effective_radius:
            matches.append(
                {
                    "user": user,
                    "user_id": user.id,
                    "display_name": user.display_name,
                    "district_id": user.district_id,
                    "neighbourhood": user.neighbourhood,
                    "distance_km": round(dist, 3),
                    "vulnerability_group": user.vulnerability_group,
                }
            )
    matches.sort(key=lambda item: item["distance_km"])
    return matches
