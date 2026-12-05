"""DBSCAN hotspot clustering wrapper operating on synthetic fire observations."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.db.models import FireObservation
from app.ml.fire_clustering import detect_fire_clusters
from app.services.geospatial import haversine_km


def run_hotspot_clustering(
    db: Session,
    eps_km: float = 3.0,
    min_samples: int = 3,
    limit: int = 200,
) -> dict[str, Any]:
    """Run Person 2's DBSCAN clustering on recent synthetic FireObservation rows."""
    obs_rows = (
        db.query(FireObservation)
        .order_by(FireObservation.observation_time.desc())
        .limit(limit)
        .all()
    )
    if not obs_rows:
        return {
            "status": "insufficient_data",
            "clusters": [],
            "total_observations": 0,
            "noise_count": 0,
            "eps_km": eps_km,
            "min_samples": min_samples,
            "clustered_at": datetime.now(timezone.utc).isoformat(),
        }

    records = [
        {
            "id": o.id,
            "latitude": o.latitude,
            "longitude": o.longitude,
            "frp": o.frp,
            "confidence": o.confidence,
            "observation_time": o.observation_time.isoformat(),
            "district_id": o.district_id,
            "district_name": o.district_name,
        }
        for o in obs_rows
    ]

    result = detect_fire_clusters(records, eps_km=eps_km, min_samples=min_samples)
    clusters = result.get("clusters", [])
    detections = result.get("detections", [])

    # Enrich each cluster with geographic spread (max distance from centroid in km)
    enriched_clusters: list[dict[str, Any]] = []
    for cl in clusters:
        cid = cl["cluster_id"]
        c_lat = cl["centroid_latitude"]
        c_lon = cl["centroid_longitude"]
        members = [d for d in detections if d.get("cluster_id") == cid]
        spread_km = 0.0
        if members:
            spread_km = round(
                max(haversine_km(c_lat, c_lon, m["latitude"], m["longitude"]) for m in members),
                3,
            )
        districts = sorted({m.get("district_name", "Unknown") for m in members if m.get("district_name")})
        enriched_clusters.append(
            {
                **cl,
                "spread_km": spread_km,
                "districts": districts,
                "cluster_timestamp": cl.get("last_observation_time") or datetime.now(timezone.utc).isoformat(),
            }
        )

    # Persist cluster_id back to FireObservation rows
    id_to_cluster = {d["id"]: d.get("cluster_id") for d in detections if "id" in d}
    for o in obs_rows:
        if o.id in id_to_cluster:
            cid = id_to_cluster[o.id]
            o.cluster_id = None if cid == -1 else cid
    db.flush()

    return {
        "status": "success" if enriched_clusters else "normal",
        "clusters": enriched_clusters,
        "total_observations": len(records),
        "noise_count": result.get("summary", {}).get("noise_count", 0),
        "eps_km": eps_km,
        "min_samples": min_samples,
        "clustered_at": datetime.now(timezone.utc).isoformat(),
    }
