"""Unified 4-level Sentinel severity and 0-100 explainable priority scoring engine.

Adapts Person 3's weighted risk engine and banned-phrase guardrails for the
synthetic Nova City demonstration environment.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional


SEVERITY_LABELS = {
    1: "Normal",
    2: "Elevated",
    3: "High",
    4: "Critical",
}

BANNED_PHRASES = [
    "definitely caused",
    "will reach",
    "confirmed garbage burning",
    "confirmed agricultural burning",
    "confirmed waste burning",
    "confirmed forest fire",
    "predicts the exact source",
    "proves causation",
    "causation confirmed",
    "source identified as",
    "directly caused by",
    "is the cause of",
    "responsible for the pollution",
]


@dataclass(frozen=True)
class PriorityWeights:
    air_quality_max: float = 30.0
    fire_density_max: float = 20.0
    residential_proximity_max: float = 20.0
    wind_alignment_max: float = 15.0
    persistence_trend_max: float = 15.0


DEFAULT_WEIGHTS = PriorityWeights()


def check_banned_phrases(text: str) -> list[str]:
    """Verify explanation text avoids causal claims."""
    lower = text.lower()
    return [p for p in BANNED_PHRASES if p in lower]


def classify_severity(score: float, pm25: Optional[float] = None, pm10: Optional[float] = None) -> tuple[int, str]:
    """Determine unified 1-4 severity level from priority score and threshold bands."""
    level = 1
    if score >= 75.0 or (pm25 is not None and pm25 >= 150.0) or (pm10 is not None and pm10 >= 250.0):
        level = 4
    elif score >= 52.0 or (pm25 is not None and pm25 >= 75.0) or (pm10 is not None and pm10 >= 150.0):
        level = 3
    elif score >= 28.0 or (pm25 is not None and pm25 >= 35.0) or (pm10 is not None and pm10 >= 60.0):
        level = 2
    return level, SEVERITY_LABELS[level]


def calculate_priority_score(
    pm25: Optional[float] = None,
    pm10: Optional[float] = None,
    fire_hotspot_count: int = 0,
    total_frp: float = 0.0,
    nearest_user_km: Optional[float] = None,
    affected_users_count: int = 0,
    wind_alignment: str = "unknown",
    wind_speed_kmh: Optional[float] = None,
    affected_sensors_count: int = 1,
    persistence_ticks: int = 1,
    trend_rising: bool = False,
    weights: PriorityWeights = DEFAULT_WEIGHTS,
) -> dict[str, Any]:
    """Calculate explainable 0-100 investigation priority score and 1-4 severity level.

    Formula:
      1. Air quality intensity (0-30): normalized from PM2.5 (ref 15..160) & PM10 (ref 30..260).
      2. Fire hotspot density (0-20): normalized from hotspot count (ref 10) & total FRP (ref 150 MW).
      3. Residential proximity (0-20): closer simulated residential clusters & higher affected count.
      4. Wind alignment (0-15): potentially_aligned=1.0, weakly_aligned=0.5, not_aligned=0.1, unknown=0.2.
      5. Persistence & trend (0-15): multi-sensor corroboration + persistence ticks + rising trend.
    """
    # 1. Air quality intensity (max 30)
    pm25_norm = min(1.0, max(0.0, ((pm25 or 0.0) - 15.0) / 145.0)) if pm25 is not None else 0.0
    pm10_norm = min(1.0, max(0.0, ((pm10 or 0.0) - 30.0) / 230.0)) if pm10 is not None else 0.0
    aq_score = round(weights.air_quality_max * max(pm25_norm, pm10_norm * 0.9), 2)

    # 2. Fire hotspot density (max 20)
    count_norm = min(1.0, fire_hotspot_count / 10.0)
    frp_norm = min(1.0, total_frp / 150.0)
    fire_score = round(weights.fire_density_max * (0.6 * count_norm + 0.4 * frp_norm), 2)

    # 3. Residential proximity (max 20)
    if nearest_user_km is not None:
        dist_factor = max(0.0, min(1.0, 1.0 - (nearest_user_km / 5.0)))
    else:
        dist_factor = 0.0
    pop_factor = min(1.0, affected_users_count / 15.0)
    prox_score = round(weights.residential_proximity_max * (0.6 * dist_factor + 0.4 * pop_factor), 2)

    # 4. Wind alignment (max 15)
    align_mult = {
        "potentially_aligned": 1.0,
        "weakly_aligned": 0.55,
        "not_aligned": 0.1,
        "unknown": 0.2,
    }.get(wind_alignment, 0.2)
    speed_mult = 1.0 if (wind_speed_kmh or 0.0) >= 8.0 else 0.7
    wind_score = round(weights.wind_alignment_max * align_mult * speed_mult, 2)

    # 5. Persistence & trend (max 15)
    sensor_norm = min(1.0, affected_sensors_count / 4.0)
    persist_norm = min(1.0, persistence_ticks / 5.0)
    trend_bonus = 0.2 if trend_rising else 0.0
    persist_score = round(weights.persistence_trend_max * min(1.0, 0.45 * sensor_norm + 0.35 * persist_norm + trend_bonus), 2)

    total_score = round(min(100.0, aq_score + fire_score + prox_score + wind_score + persist_score), 1)
    severity_level, severity_label = classify_severity(total_score, pm25=pm25, pm10=pm10)

    breakdown = {
        "air_quality_intensity": aq_score,
        "fire_hotspot_density": fire_score,
        "residential_proximity": prox_score,
        "wind_alignment": wind_score,
        "persistence_and_trend": persist_score,
    }

    reasons: list[str] = []
    if pm25 is not None:
        reasons.append(f"PM2.5 at {pm25:.1f} µg/m³")
    if fire_hotspot_count > 0:
        reasons.append(f"{fire_hotspot_count} simulated fire hotspots (FRP {total_frp:.1f} MW)")
    if affected_users_count > 0:
        reasons.append(f"{affected_users_count} simulated residents within alert radius")
    if wind_alignment == "potentially_aligned":
        reasons.append("downwind alignment detected")
    if trend_rising:
        reasons.append("rising particulate trend")

    reason_text = "; ".join(reasons) if reasons else "within simulated normal baseline"
    explanation = (
        f"Simulated incident — possible hazard with {severity_label} investigation priority "
        f"({total_score:.1f}/100): {reason_text}."
    )

    return {
        "priority_score": total_score,
        "severity_level": severity_level,
        "severity_label": severity_label,
        "factor_breakdown": breakdown,
        "explanation": explanation,
        "calculated_at": datetime.now(timezone.utc).isoformat(),
    }
