"""Fire hotspot spatial analysis and district-level aggregation."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.db.models import FireObservation
from app.ml.hotspot_clustering import run_hotspot_clustering


def analyze_fire_hotspots(db: Session, eps_km: float = 3.0, min_samples: int = 3) -> dict[str, Any]:
    """Perform DBSCAN clustering and district-level spatial aggregation on synthetic fires."""
    cluster_res = run_hotspot_clustering(db, eps_km=eps_km, min_samples=min_samples)
    obs_rows = db.query(FireObservation).order_by(FireObservation.observation_time.desc()).limit(200).all()

    by_district: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"district_id": "", "district_name": "", "count": 0, "total_frp": 0.0, "max_frp": 0.0}
    )
    for o in obs_rows:
        d = by_district[o.district_id]
        d["district_id"] = o.district_id
        d["district_name"] = o.district_name
        d["count"] += 1
        if o.frp is not None:
            d["total_frp"] = round(d["total_frp"] + o.frp, 1)
            d["max_frp"] = max(d["max_frp"], o.frp)

    return {
        "clusters": cluster_res["clusters"],
        "cluster_count": len(cluster_res["clusters"]),
        "total_observations": cluster_res["total_observations"],
        "noise_count": cluster_res["noise_count"],
        "by_district": sorted(by_district.values(), key=lambda x: x["count"], reverse=True),
        "analyzed_at": datetime.now(timezone.utc).isoformat(),
    }
